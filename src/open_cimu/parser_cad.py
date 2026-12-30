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
from open_cimu.model import (
    CadComponent,
    CadSheet,
    CadWire,
    LintFinding,
    ProjectDossier,
)
from open_cimu.netlist import extract_netlist

# ---------------------------------------------------------------------------
# Verified type-code catalog (135 codes, clean-room from corpus analysis)
# ---------------------------------------------------------------------------

# code -> (family, description)
TYPE_CATALOG: dict[str, tuple[str, str]] = {
    "1": ("graphic", "Drawing graphic"),
    "2": ("graphic", "Drawing primitive"),
    "3": ("graphic", "Drawing primitive"),
    "4": ("graphic", "Drawing primitive"),
    "5": ("graphic", "Drawing primitive"),
    "6": ("graphic", "Drawing primitive"),
    "8": ("annotation", "Text / graphic annotation"),
    "20000": ("annotation", "2D/3D simulation marker"),
    "1000": ("motor", "3-Phase Motor (U1/V1/W1/PE)"),
    "1001": ("motor", "3-Phase Star-Delta Motor (6-terminal + PE)"),
    "1002": ("motor", "AC Motor (U1/V1)"),
    "1003": ("motor", "2-Winding 3-Phase Motor (U1/V1/W1/U2/V2/W2 + PE)"),
    "1004": ("motor", "3-Phase Wound-Rotor Motor (U1/V1/W1 + Rotor K/L/M)"),
    "1006": ("motor", "DC / PM Motor (A1/A2/PE)"),
    "1007": ("motor", "DC Shunt Motor (A1/A2 + Field F1/F2/PE)"),
    "2000": ("contactor", "2-Pole Contactor Main Contacts"),
    "2001": ("contactor", "3-Pole Contactor Main Contacts"),
    "2006": ("contactor", "1-Pole Main Contact"),
    "2008": ("contactor", "3-Pole Contactor Main Contacts (Alt)"),
    "3000": ("rail", "L phase rail"),
    "3001": ("rail", "N neutral rail"),
    "3002": ("rail", "PE earth terminal"),
    "3003": ("rail", "Dual AC L/N rail"),
    "3004": ("rail", "3-Phase L1/L2/L3 Supply Rail"),
    "3005": ("rail", "3-Phase Supply Rail (L1/L2/L3/PE)"),
    "3007": ("rail", "3-Phase + N + PE Supply Rail"),
    "3008": ("rail", "+24V power rail"),
    "3009": ("rail", "0V power rail"),
    "3010": ("rail", "Dual DC +/- rail"),
    "3011": ("rail", "3-Phase Supply Bar"),
    "3012": ("rail", "1-Phase Transformer"),
    "3013": ("rail", "DC Power Supply"),
    "3014": ("rail", "DC Power Supply (+PE)"),
    "4000": ("wire", "AC phase (L) wire"),
    "4001": ("junction", "Junction dot (connection node)"),
    "4002": ("terminal", "Connector bridge / link line marker"),
    "4003": ("terminal", "Terminal / connector marker (left)"),
    "4004": ("terminal", "Terminal / connector marker"),
    "4009": ("wire", "AC neutral (N) wire"),
    "4010": ("wire", "Protective earth (PE) wire"),
    "4011": ("terminal", "2-Pin terminal block / connector"),
    "4012": ("terminal", "Terminal label marker"),
    "4018": ("wire", "DC positive / signal / ladder wire"),
    "4019": ("wire", "DC negative wire"),
    "5000": ("protection", "1-Pole Fuse"),
    "5001": ("protection", "2-Pole Fuse / Disconnect Holder"),
    "5002": ("protection", "2-Pole Fuse Holder / Protection Element"),
    "5003": ("protection", "3-Pole Fuse / Disconnector"),
    "5008": ("protection", "3-Pole Fuse Holder / Protection Element"),
    "6000": ("protection", "1-Pole Circuit Breaker"),
    "6001": ("protection", "2-Pole Circuit Breaker"),
    "6002": ("protection", "2-Pole Circuit Breaker (L+N)"),
    "6003": ("protection", "3-Pole Circuit Breaker"),
    "6006": ("protection", "4-Pole Residual-Current Breaker"),
    "6007": ("protection", "3-Pole Thermal Overload Relay"),
    "6008": ("protection", "2-Pole Thermal-Magnetic Breaker"),
    "6009": ("protection", "3-Pole Motor Protection Breaker"),
    "6010": ("protection", "1-Pole Thermal-Magnetic Breaker"),
    "6011": ("protection", "2-Pole Thermal-Magnetic Circuit Breaker"),
    "6017": ("protection", "3P+N Molded-Case Circuit Breaker 2D Panel Unit"),
    "7000": ("contact", "Auxiliary NO Contact"),
    "7001": ("contact", "Auxiliary NC Contact"),
    "7004": ("contact", "On-Delay Timer NO Contact"),
    "7005": ("contact", "On-Delay Timer NC Contact"),
    "7006": ("contact", "On-Delay Timer Changeover Contact"),
    "7007": ("contact", "On-Delay Timer SPDT Contact"),
    "7008": ("contact", "Off-Delay Timer NO Contact"),
    "7009": ("contact", "Off-Delay Timer NC Contact"),
    "7018": ("contactor", "3-Pole Contactor 2D Pictorial Panel Unit"),
    "7500": ("sensor", "2-Wire Proximity / Magnetic Sensor"),
    "7501": ("sensor", "3-Wire Proximity Sensor (+/-/S)"),
    "7506": ("sensor", "2-Wire Proximity / Magnetic Sensor"),
    "7512": ("sensor", "2-Wire Proximity / Magnetic Sensor"),
    "7513": ("sensor", "3-Wire Proximity Sensor (+/-/S)"),
    "7520": ("sensor", "2-Wire Proximity / Magnetic Sensor"),
    "7526": ("sensor", "2-Wire Proximity / Magnetic Sensor"),
    "7532": ("sensor", "2-Wire Proximity / Magnetic Sensor"),
    "7551": ("sensor", "2-Wire Proximity / Magnetic Sensor"),
    "7559": ("sensor", "2-Wire Proximity / Magnetic Sensor"),
    "8000": ("input", "Pushbutton NO"),
    "8001": ("input", "Pushbutton NC"),
    "8004": ("input", "Pushbutton NC"),
    "8005": ("input", "Emergency Stop Pushbutton NC (11/12)"),
    "8008": ("input", "Pushbutton switch"),
    "8009": ("input", "Limit Switch NC (11/12)"),
    "8011": ("input", "Selector Changeover Switch (11/12/14)"),
    "8012": ("input", "Limit switch"),
    "8013": ("input", "Roller Limit Switch NC (11/12)"),
    "8014": ("input", "Limit Switch NO+NC (11/12/13/14)"),
    "8016": ("input", "Thermal Overload NO Contact (97/98)"),
    "8017": ("input", "Thermal Overload NC Contact (95/96)"),
    "8018": ("input", "Thermal Overload NO+NC Contact (95/96/97/98)"),
    "8023": ("input", "2D Panel Pushbutton / Control Element"),
    "8100": ("input", "2D Pictorial Pushbutton / Control Block"),
    "9000": ("output", "Contactor Coil"),
    "9003": ("output", "Solenoid valve coil"),
    "9004": ("output", "On-Delay Timer Coil"),
    "9005": ("output", "Off-Delay Timer Coil"),
    "9008": ("output", "Pilot lamp"),
    "9009": ("output", "Pilot Lamp (Indicator)"),
    "9013": ("output", "Pilot Lamp (Flashing)"),
    "9041": ("output", "Phase-Failure Relay / Voltage Monitor (RFF)"),
    "10000": ("gate", "AND gate (2-input)"),
    "10010": ("gate", "OR gate (2-input)"),
    "10050": ("ladder", "Ladder NO contact"),
    "10051": ("ladder", "Ladder NC contact"),
    "10060": ("ladder", "Ladder output coil"),
    "10061": ("ladder", "Ladder Set coil"),
    "10062": ("ladder", "Ladder Reset coil"),
    "10066": ("ladder", "Ladder TON timer"),
    "10067": ("ladder", "Ladder Timer Block (IN/Q, time base + preset)"),
    "10068": ("ladder", "Ladder Timer Block (IN/Q, time base + preset)"),
    "10069": ("ladder", "Ladder Timer Block (IN/Q, extended preset)"),
    "10063": ("ladder", "Ladder Counter Block (R/C/D/Q, preset)"),
    "10100": ("grafcet", "GRAFCET Initial Step"),
    "10101": ("grafcet", "GRAFCET Step"),
    "10102": ("grafcet", "GRAFCET Transition"),
    "10103": ("grafcet", "GRAFCET Action Block"),
    "10106": ("grafcet", "GRAFCET Link Node"),
    "10108": ("grafcet", "GRAFCET Step Tag Marker"),
    "10202": ("plc", "Siemens LOGO! PLC module"),
    "10203": ("plc", "Siemens S7-1200 PLC module"),
    "10204": ("plc", "PLC Input Terminal Strip (I0.x)"),
    "10205": ("plc", "PLC Output Terminal Strip (Q0.x)"),
    "10206": ("plc", "Generic PLC Module (with IP address)"),
    "10500": ("pneumatic", "Single-acting pneumatic cylinder"),
    "10501": ("pneumatic", "Double-acting pneumatic cylinder"),
    "1051": ("power", "3-Phase Resistor Bank (1/3/5-2/4/6)"),
    "1052": ("power", "3-Phase Autotransformer (1/4/7-2/5/8-3/6/9)"),
    "1053": ("power", "3-Phase Generator (1/3/5-2/4/6/PE)"),
    "1054": ("power", "1-Phase Generator (L1/N/PE-U/V/W/PE)"),
    "1055": ("power", "3-Phase Generator (L1/L2/L3/PE-U/V/W/PE)"),
    "1057": ("power", "DC Generator / Variator (L1/N/PE-M1/M2)"),
    "1058": ("power", "DC Generator with Field (L1/N/PE-M1/M2-F1/F2)"),
    "1061": ("power", "Drive Controller (RA/RC/IN/V+/AI/0V)"),
}

WIRE_CODES = {"4000", "4009", "4010", "4018", "4019"}
JUNCTION_CODE = "4001"
CYLINDER_CODES = {"10500", "10501"}
# Parser-side PLC set: whose record tail carries the module IP address
# (10202/10203 Siemens, 10206 generic -CLP). Netlist-side PLC pin maps
# stay in netlist.PLC_CODES.
PLC_CODES = {"10202", "10203", "10206"}

# Non-electrical families: mapped graphic / annotation records never raise the
# unmapped-code lint warning (CIM001) — they are drawing chrome, not devices.
NON_ELECTRICAL_FAMILIES = frozenset({"graphic", "annotation"})

# Wire role by type code (AC/DC/PE color semantics, verified counts: 12/118/7/1788/453)
WIRE_ROLES = {
    "4000": "phase",
    "4009": "neutral",
    "4010": "pe",
    "4018": "signal",
    "4019": "negative",
}

DATE_RE = re.compile(r"^\d{1,2}-[A-Za-z]{3}-\d{4}$")
INT_RE = re.compile(r"^-?\d+$")

_KNOWN_LABEL_SLOT = 1  # type token part index holding the primary label

# Title-block field layout (0-based, normalized): [0..5] padded header/author
# slots, [6]=date, [7]=sheet, [8]=total_sheets, [9]=title, then 14
# visibility/grid flags (before the ***$$$&&& terminator).
_TB_DATE, _TB_SHEET, _TB_TOTAL, _TB_TITLE = 6, 7, 8, 9


def _to_int(token: str, default: int = 0) -> int:
    try:
        return int(token)
    except ValueError:
        return default


def _to_float(token: str, default: float = 0.0) -> float:
    try:
        return float(token)
    except ValueError:
        return default


# ---------------------------------------------------------------------------
# Record tokenizer
# ---------------------------------------------------------------------------

def tokenize_records(body: str) -> list[list[str]]:
    """Split a record body into raw token runs using the variable-length rule.

    The body is the text between ``CADe_SIMU*`` and the first ``$$$``. Each
    record starts at ``i`` (``rec_id = tokens[i]``), its type token
    ``tokens[i+1]`` contains ``#``, and it ends at the next token ``j >= i+2``
    containing ``#`` (``<net2>#<tail_extra>``). Truncated runs (no closing
    ``#`` token) are returned as-is so the caller can lint them.
    """
    tokens = body.split("*")
    if tokens and tokens[0].startswith("CADe_SIMU"):
        tokens = tokens[1:]
    records: list[list[str]] = []
    i = 0
    n = len(tokens)
    while i < n - 1:
        type_tok = tokens[i + 1]
        if "#" not in type_tok:
            i += 1
            continue
        j = i + 2
        while j < n and "#" not in tokens[j]:
            j += 1
        if j >= n:  # truncated record: no closing net2 token
            records.append(tokens[i:n])
            break
        records.append(tokens[i : j + 1])
        i = j + 1
    return records


# ---------------------------------------------------------------------------
# Record parsing
# ---------------------------------------------------------------------------

def _split_tail(token: str) -> tuple[int, str]:
    """Split a ``net2#extra`` token into (net2, tail_extra)."""
    if "#" in token:
        net2_s, tail = token.split("#", 1)
        return _to_int(net2_s), tail
    return _to_int(token), ""


_VALVE_MODE_MAP = {
    "0": "monostable_3_2",
    "1": "monostable_5_2",
    "6": "bistable_5_2",
}


def _cylinder_params(type_parts: list[str], tail: str, valve_code: str = "") -> dict[str, str]:
    """Pneumatic subfields: [1]=tag, [3]=extend speed %, [4]=retract speed %,
    [5]=retracted limit, [7]=extended limit, [11]=extend solenoid; the record
    tail carries the retract solenoid (ev2/... for bistable 5/2 valves, or
    spring-return / stale residue for monostable/single-acting). ``valve_code``
    is ``tokens[19]`` (``0``=monostable 3/2, ``1``=monostable 5/2,
    ``6``=bistable 5/2)."""

    def part(i: int) -> str:
        return type_parts[i].strip() if len(type_parts) > i else ""

    return {
        "tag": part(1),
        "extend_speed_pct": part(3),
        "retract_speed_pct": part(4),
        "retracted_limit": part(5),
        "extended_limit": part(7),
        "extend_solenoid": part(11),
        "retract_solenoid": tail,
        "valve_code": valve_code,
        "valve_type": _VALVE_MODE_MAP.get(valve_code, "unknown"),
    }


def parse_record(tokens: list[str], idx: int = 0) -> CadComponent | CadWire:
    """Parse one raw record token run (with its sequential ``idx``)."""
    rec_id = _to_int(tokens[0]) if tokens else 0
    type_parts = tokens[1].split("#") if len(tokens) > 1 and "#" in tokens[1] else [""]
    type_code = type_parts[0]
    label = type_parts[_KNOWN_LABEL_SLOT] if len(type_parts) > _KNOWN_LABEL_SLOT else ""
    pin_labels = [p for p in type_parts[2:]]

    family, description = TYPE_CATALOG.get(type_code, ("unknown", "Unmapped type code"))
    mapped = type_code in TYPE_CATALOG

    if type_code in WIRE_CODES or type_code == JUNCTION_CODE:
        x, y = _to_float(tokens[10]), _to_float(tokens[11])
        x2, y2 = _to_float(tokens[12]), _to_float(tokens[13])
        if type_code == JUNCTION_CODE:
            # Junction dots are degenerate points (x == x2, y == y2, 787/787
            # corpus records); normalize any stray endpoint to the node point.
            x2, y2 = x, y
        net1 = _to_int(tokens[23]) if len(tokens) > 23 else 0
        net2, _tail = _split_tail(tokens[24]) if len(tokens) > 24 else (0, "")
        return CadWire(
            idx=idx,
            rec_id=rec_id,
            kind="junction" if type_code == JUNCTION_CODE else "wire",
            x=x,
            y=y,
            x2=x2,
            y2=y2,
            net_id=net1 or net2,
            type_code=type_code,
            role=WIRE_ROLES.get(type_code, ""),
        )

    n = len(tokens)
    if type_code in CYLINDER_CODES and n >= 26:
        flags = tokens[2:11]
        x, y = _to_float(tokens[11]), _to_float(tokens[12])
        bx, by = _to_float(tokens[15]), _to_float(tokens[16])
        w, h = _to_float(tokens[17]), _to_float(tokens[18])
        net1 = _to_int(tokens[24])
        net2, tail = _split_tail(tokens[25])
        valve_code = tokens[19].strip() if n > 19 else ""
        params = _cylinder_params(type_parts, tail, valve_code=valve_code)
    else:
        flags = tokens[2:10]
        x, y = _to_float(tokens[10]), _to_float(tokens[11])
        x2, y2 = _to_float(tokens[12]), _to_float(tokens[13])
        bx, by = _to_float(tokens[14]), _to_float(tokens[15])
        w, h = _to_float(tokens[16]), _to_float(tokens[17])
        net1 = _to_int(tokens[23]) if n > 23 else 0
        net2, tail = _split_tail(tokens[24]) if n > 24 else (0, "")
        params = {}

        def part(i: int) -> str:
            return type_parts[i].strip() if len(type_parts) > i else ""

        if type_code in ("10066", "10067", "10068", "10069"):
            # Timer blocks: IN/Q pins, time base + preset subfields
            params = {"in": part(3), "q": part(4), "time_base": part(5), "preset": part(6)}
        elif type_code == "10063":
            # Counter block: R/C/D/Q pins + preset/accum subfields
            params = {
                "r": part(3),
                "c": part(4),
                "d": part(5),
                "q": part(6),
                "preset": part(7),
                "accum": part(8),
            }
        elif type_code in PLC_CODES:
            params = {"ip": tail}

    # Non-wire (x2, y2) is stale drag residue — always ignored, except for
    # the 4002 connector link-line marker whose x2/y2 are real segment ends.
    keep_x2 = type_code == "4002"
    return CadComponent(
        idx=idx,
        rec_id=rec_id,
        type_code=type_code,
        label=label,
        pin_labels=pin_labels,
        flags=flags,
        x=x,
        y=y,
        x2=x2 if keep_x2 else 0.0,
        y2=y2 if keep_x2 else 0.0,
        bx=bx,
        by=by,
        w=w,
        h=h,
        net1=net1,
        net2=net2,
        tail_extra=tail,
        family=family,
        description=description,
        token_count=n,
        raw_tokens=tokens,
        mapped=mapped,
        params=params,
    )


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
                if f.strip()
                and not INT_RE.match(f.strip())
                and not DATE_RE.match(f.strip())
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
