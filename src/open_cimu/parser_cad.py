"""Clean-room parser for the CADe_SIMU single-line schematic stream format.

Parsing-only module (one-way flow: ``parser -> netlist -> analysis``).

Stream layout (cp1252, single line)::

    CADe_SIMU*<records>$$$<sheet_meta>&&&<titleblock>

Records are ``*``-separated token runs: each record starts at ``rec_id``
(``tokens[i]``) followed by a type token (``tokens[i+1]``, containing ``#``)
and ends at the next token ``j >= i+2`` containing ``#`` (``net2#extra``).

- Standard records (25 tokens): ``[10..13]=x,y,x2,y2``, ``[14..17]=bx,by,w,h``,
  ``[23]=net1``, ``[24]=net2#extra``.
- Pneumatic cylinders 10500/10501 (26 tokens): 9 flags in ``[2..10]`` so
  ``[11..14]=x,y,x2,y2``, ``[15..18]=bx,by,w,h``, ``[24]=net1``,
  ``[25]=net2#extra`` (retract solenoid / tag).

Verified geometry contract (22-file corpus, 4,183 records, 100% exact parse):
``bx, by`` are relative offsets from ``(x, y)``; non-wire ``(x2, y2)`` is
stale drag residue (always ignored, except the ``4002`` connector link line); two real files carry stale record bytes
after the first ``***$$$&&&`` terminator (always split on the FIRST ``$$$`` /
``&&&``); wire codes carry AC/DC/PE roles (4000 L, 4009 N, 4018 +/signal,
4019 -, 4010 PE, 4001 junction dot). Every parsed record receives a unique
sequential ``idx`` — ``rec_id`` is NOT unique (copy-paste duplicates in 10/22
samples).
"""

from __future__ import annotations

import re

from open_cimu.limits import MAX_RECORDS
from open_cimu.model import CadComponent as CadComponent  # noqa: PLC0414
from open_cimu.model import (
    CadSheet,
    CadWire,
    LintFinding,
    ProjectDossier,
)
from open_cimu.netlist import extract_netlist
from open_cimu.parser_cad_catalog import (
    CYLINDER_CODES,
    NON_ELECTRICAL_FAMILIES,
    PLC_CODES,
    TYPE_CATALOG,
    WIRE_ROLES,
)
from open_cimu.parser_cad_catalog import JUNCTION_CODE as JUNCTION_CODE  # noqa: PLC0414
from open_cimu.parser_cad_catalog import WIRE_CODES as WIRE_CODES  # noqa: PLC0414
from open_cimu.parser_cad_records import (
    _to_int,
    parse_record,
    tokenize_records,
)

DATE_RE = re.compile(r"^\d{1,2}-[A-Za-z]{3}-\d{4}$")
INT_RE = re.compile(r"^-?\d+$")

# Title-block field layout (0-based, normalized): [0..5] padded header/author
# slots, [6]=date, [7]=sheet, [8]=total_sheets, [9]=title, then 14
# visibility/grid flags (before the ***$$$&&& terminator).
_TB_DATE, _TB_SHEET, _TB_TOTAL, _TB_TITLE = 6, 7, 8, 9


# ---------------------------------------------------------------------------
# Trailer parsing (sheet meta + title block)
# ---------------------------------------------------------------------------


def parse_trailer(trailer: str) -> CadSheet:
    """Parse ``$$$<sheet_meta>&&&<titleblock>`` into a CadSheet.

    Always splits on the FIRST ``$$$`` / ``&&&`` and truncates the title block
    at the first ``$$$``: two real files carry stale record bytes from an
    older, longer save after the first ``***$$$&&&`` terminator.
    """
    sheet = CadSheet()
    if "$$$" not in trailer:
        return sheet
    meta_part, _, title_part = trailer.partition("&&&")
    meta_tokens = meta_part.replace("$$$", "", 1).split("*")
    sheet.meta = meta_tokens
    numeric = [t for t in meta_tokens if INT_RE.match(t)]
    if len(numeric) >= 2:  # sheet_meta ends with *<W>*<H>
        sheet.width = float(numeric[-2])
        sheet.height = float(numeric[-1])

    fields = title_part.split("$$$", 1)[0].split("*") if title_part else []
    if fields and fields[0] == "":
        fields = fields[1:]  # drop the empty field emitted by the &&&* separator
    sheet.raw_title_fields = fields

    def field(idx: int) -> str:
        return fields[idx].strip() if len(fields) > idx else ""

    date = field(_TB_DATE)
    if not DATE_RE.match(date):  # robustness fallback for odd layouts
        date = next((f.strip() for f in fields if DATE_RE.match(f.strip())), "")
    title = field(_TB_TITLE)
    if not title:
        title = next(
            (
                f.strip()
                for f in fields
                if f.strip() and not INT_RE.match(f.strip()) and not DATE_RE.match(f.strip())
            ),
            "",
        )
    sheet.titleblock = {
        "date": date,
        "sheet": field(_TB_SHEET),
        "total_sheets": field(_TB_TOTAL),
        "title": title,
    }
    return sheet


# ---------------------------------------------------------------------------
# Stream parsing entry point
# ---------------------------------------------------------------------------


def parse_stream(name: str, data: bytes | str) -> ProjectDossier:
    """Parse one CADe_SIMU stream (cp1252 bytes or already-decoded text).

    Runs the netlist extraction (topology only); logic solving, PLC I/O
    cross-referencing, and lint run in the analysis stage
    (:func:`open_cimu.analysis.analyze_dossier`).
    """
    text = data if isinstance(data, str) else data.decode("cp1252", errors="replace")
    dossier = ProjectDossier(source=name)

    # Split on the FIRST $$$ only: stale bytes from older saves may follow the
    # real ***$$$&&& trailer and must never leak into the record body.
    body, sep, trailer = text.partition("$$$")
    if not sep:
        dossier.findings.append(
            LintFinding(
                code="CIM006",
                severity="warning",
                message="stream has no $$$ trailer separator",
            )
        )
    dossier.sheet = parse_trailer(f"{sep}{trailer}")
    if not dossier.sheet.width or not dossier.sheet.height:
        dossier.findings.append(
            LintFinding(
                code="CIM006",
                severity="info",
                message="missing or invalid trailer sheet size (using fallback)",
            )
        )
        dossier.sheet.width = dossier.sheet.width or 279.0
        dossier.sheet.height = dossier.sheet.height or 210.0

    records = tokenize_records(body)
    if len(records) > MAX_RECORDS:
        from open_cimu.limits import LimitExceededError

        raise LimitExceededError("MAX_RECORDS", len(records), MAX_RECORDS)

    seen_ids: set[int] = set()
    for ridx, tokens in enumerate(records, start=1):
        rec_id = _to_int(tokens[0]) if tokens else 0
        if len(tokens) < 25 or "#" not in (tokens[1] if len(tokens) > 1 else ""):
            dossier.findings.append(
                LintFinding(
                    code="CIM002",
                    severity="warning",
                    message=f"truncated or malformed record ({len(tokens)} tokens)",
                    idx=ridx,
                    rec_id=rec_id,
                )
            )
            continue
        if rec_id in seen_ids:
            dossier.findings.append(
                LintFinding(
                    code="CIM008",
                    severity="info",
                    message="duplicate record id (keyed by sequential idx)",
                    idx=ridx,
                    rec_id=rec_id,
                )
            )
        seen_ids.add(rec_id)
        item = parse_record(tokens, idx=ridx)
        if isinstance(item, CadWire):
            dossier.wires.append(item)
        else:
            if not item.mapped and item.family not in NON_ELECTRICAL_FAMILIES:
                dossier.findings.append(
                    LintFinding(
                        code="CIM001",
                        severity="warning",
                        message=(
                            f"unmapped type code {item.type_code} "
                            "(geometry, label, and nets preserved)"
                        ),
                        idx=ridx,
                        rec_id=rec_id,
                    )
                )
            dossier.components.append(item)
    dossier.record_count = len(records)

    nets, net_findings = extract_netlist(dossier.components, dossier.wires)
    dossier.nets = nets
    dossier.findings.extend(net_findings)
    return dossier


__all__ = [
    "CYLINDER_CODES",
    "NON_ELECTRICAL_FAMILIES",
    "PLC_CODES",
    "TYPE_CATALOG",
    "WIRE_ROLES",
    "parse_record",
    "parse_stream",
    "parse_trailer",
    "tokenize_records",
]
