"""Clean-room parser for the CADe_SIMU single-line schematic stream format.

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

- ``bx, by`` are RELATIVE offsets from ``(x, y)`` on a 3-unit grid; the
  absolute box is ``(x+bx, y+by, w, h)``.
- Non-wire ``(x2, y2)`` values are stale drag residue (e.g. ``-279, -93``)
  and are always ignored (zeroed) for components.
- Two real files carry stale record bytes after the first ``***$$$&&&``
  terminator: always split on the FIRST ``$$$`` / ``&&&`` and truncate the
  title block at the first ``$$$`` — never rsplit.
- Wire codes carry AC/DC roles: 4000 = AC phase (L), 4009 = AC neutral (N),
  4018 = DC positive / signal / ladder, 4019 = DC negative, 4001 = junction
  dot (degenerate point: ``x == x2 and y == y2``).
"""

from __future__ import annotations

import re

from open_cimu.limits import MAX_RECORDS
from open_cimu.model import (
    CadComponent,
    CadNet,
    CadSheet,
    CadWire,
    LintFinding,
    ProjectDossier,
)

# ---------------------------------------------------------------------------
# Verified type-code catalog (30 codes, clean-room from corpus analysis)
# ---------------------------------------------------------------------------

# code -> (family, description)
TYPE_CATALOG: dict[str, tuple[str, str]] = {
    "1002": ("motor", "AC Motor (U1/V1)"),
    "3000": ("rail", "L phase rail"),
    "3001": ("rail", "N neutral rail"),
    "3003": ("rail", "Dual AC L/N rail"),
    "3008": ("rail", "+24V power rail"),
    "3009": ("rail", "0V power rail"),
    "3010": ("rail", "Dual DC +/- rail"),
    "4000": ("wire", "AC phase (L) wire"),
    "4001": ("junction", "Junction dot (connection node)"),
    "4009": ("wire", "AC neutral (N) wire"),
    "4018": ("wire", "DC positive / signal / ladder wire"),
    "4019": ("wire", "DC negative wire"),
    "8000": ("input", "Pushbutton NO"),
    "8004": ("input", "Pushbutton NC"),
    "8008": ("input", "Pushbutton switch"),
    "8012": ("input", "Limit switch"),
    "9003": ("output", "Solenoid valve coil"),
    "9008": ("output", "Pilot lamp"),
    "10000": ("gate", "AND gate (2-input)"),
    "10010": ("gate", "OR gate (2-input)"),
    "10050": ("ladder", "Ladder NO contact"),
    "10051": ("ladder", "Ladder NC contact"),
    "10060": ("ladder", "Ladder output coil"),
    "10061": ("ladder", "Ladder Set coil"),
    "10062": ("ladder", "Ladder Reset coil"),
    "10066": ("ladder", "Ladder TON timer"),
    "10202": ("plc", "Siemens LOGO! PLC module"),
    "10203": ("plc", "Siemens S7-1200 PLC module"),
    "10500": ("pneumatic", "Single-acting pneumatic cylinder"),
    "10501": ("pneumatic", "Double-acting pneumatic cylinder"),
}

WIRE_CODES = {"4000", "4009", "4018", "4019"}
JUNCTION_CODE = "4001"
CYLINDER_CODES = {"10500", "10501"}
PLC_CODES = {"10202", "10203"}
RAIL_CODES = {"3000", "3001", "3003", "3008", "3009", "3010"}

# Wire role by type code (AC/DC color semantics, verified counts: 12/118/1788/453)
WIRE_ROLES = {
    "4000": "phase",
    "4009": "neutral",
    "4018": "signal",
    "4019": "negative",
}

# ---------------------------------------------------------------------------
# Exact component pin offsets (dx, dy) from (x, y) — verified by intersecting
# all 2,371 wire segments against component coordinates.
# ---------------------------------------------------------------------------

# code -> [(dx, dy, pin_name), ...]
PIN_OFFSETS: dict[str, list[tuple[float, float, str]]] = {
    # Power rails (bx=-12, by=-9, h=3): 1-pin (w=6) and 2-pin (w=12)
    "3000": [(0, 0, "L")],
    "3001": [(0, 0, "N")],
    "3008": [(0, 0, "+24V")],
    "3009": [(0, 0, "0V")],
    "3003": [(0, 0, "L"), (6, 0, "N")],  # dual AC L/N
    "3010": [(0, 0, "+"), (6, 0, "-")],  # dual DC +/-
    # Field inputs (bbox -18,-3,6,15): pins 13 / 14
    "8000": [(0, 0, "13"), (0, 12, "14")],
    "8004": [(0, 0, "13"), (0, 12, "14")],
    "8008": [(0, 0, "13"), (0, 12, "14")],
    "8012": [(0, 0, "13"), (0, 12, "14")],
    # Field outputs (bbox -15,-3,9,15): A1/A2 (solenoid) and X1/X2 (lamp)
    "9003": [(0, 0, "A1"), (0, 12, "A2")],
    "9008": [(0, 0, "X1"), (0, 12, "X2")],
    # AC Motor (bbox -12,-6,24,24)
    "1002": [(0, 0, "U1"), (12, 0, "V1")],
    # Ladder contacts & coils (bbox -3,-9,15,9)
    "10050": [(0, 0, "L"), (12, 0, "R")],
    "10051": [(0, 0, "L"), (12, 0, "R")],
    "10060": [(0, 0, "L"), (12, 0, "R")],
    "10061": [(0, 0, "L"), (12, 0, "R")],
    "10062": [(0, 0, "L"), (12, 0, "R")],
    # FBD gates (bbox -3,-9,21,15): IN1, IN2, OUT
    "10000": [(0, 0, "IN1"), (0, 6, "IN2"), (15, 6, "OUT")],
    "10010": [(0, 0, "IN1"), (0, 6, "IN2"), (15, 6, "OUT")],
    # Ladder TON timer (bbox -3,-9,21,15): IN, Q
    "10066": [(0, 0, "IN"), (15, 6, "Q")],
}

# Rail pin name -> CSS color class (render_svg) / net naming
RAIL_PIN_NAMES = {"L", "N", "+24V", "0V", "+", "-", "PE"}


def _logo_pins() -> list[tuple[float, float, str]]:
    """Siemens LOGO! (10202, bbox -3,-3,87,105) terminal map.

    Top (dy=0): P1=(12), P2=(18), I1..I4=(24..42) with a 6-unit terminal
    divider gap at dx=48, then I5..I8=(54..72). Bottom (dy=102): four
    dry-contact relay pairs Q1..Q4 (two terminals each).
    """
    top: list[tuple[float, float, str]] = [("P1", 12), ("P2", 18)]
    top += [(f"I{i}", 24 + 6 * (i - 1)) for i in range(1, 5)]  # I1..I4: 24,30,36,42
    top += [(f"I{i}", 54 + 6 * (i - 5)) for i in range(5, 9)]  # I5..I8: 54..72
    bottom: list[tuple[float, float, str]] = []
    for q in range(1, 5):  # Q1..Q4 pairs: 12/18, 30/36, 48/54, 66/72
        base = 12 + 18 * (q - 1)
        bottom += [(f"Q{q}", base), (f"Q{q}", base + 6)]
    return [(float(dx), 0.0, name) for name, dx in top] + [
        (float(dx), 102.0, name) for name, dx in bottom
    ]


def _s71200_pins(w: float) -> list[tuple[float, float, str]]:
    """Siemens S7-1200 (10203, bbox -3,-3,165,141) terminal map.

    Top (dy=0): L1=(9), N=(15), PE=(21), L+=(27), M=(33), 1M=(39), then the
    DI bank stepping by +6 (I0.0=(45), I0.1=(51), ...). Bottom (dy=138):
    1L=(81), then the DQ bank stepping by +6 (Q0.0=(87), Q0.1=(93), ...).
    """
    limit = w - 6.0  # keep terminals inside the module border
    top: list[tuple[float, float, str]] = [
        ("L1", 9.0),
        ("N", 15.0),
        ("PE", 21.0),
        ("L+", 27.0),
        ("M", 33.0),
        ("1M", 39.0),
    ]
    idx = 0
    dx = 45.0
    while dx <= limit:
        top.append((f"I{idx // 8}.{idx % 8}", dx))
        idx += 1
        dx += 6.0
    bottom: list[tuple[float, float, str]] = [("1L", 81.0)]
    idx = 0
    dx = 87.0
    while dx <= limit:
        bottom.append((f"Q{idx // 8}.{idx % 8}", dx))
        idx += 1
        dx += 6.0
    return [(dx, 0.0, name) for name, dx in top] + [
        (dx, 138.0, name) for name, dx in bottom
    ]


PLC_PIN_MAPS = {"10202": _logo_pins(), "10203": _s71200_pins(165.0)}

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


def _cylinder_params(type_parts: list[str], tail: str) -> dict[str, str]:
    """Pneumatic subfields: [1]=tag, [3]=extend speed %, [4]=retract speed %,
    [5]=retracted limit, [7]=extended limit, [11]=extend solenoid; the record
    tail carries the retract solenoid (ev2/... for bistable 5/2 valves, or the
    literal spring-return tag like ``-A-`` for monostable/single-acting)."""
    part = lambda i: type_parts[i].strip() if len(type_parts) > i else ""
    return {
        "tag": part(1),
        "extend_speed_pct": part(3),
        "retract_speed_pct": part(4),
        "retracted_limit": part(5),
        "extended_limit": part(7),
        "extend_solenoid": part(11),
        "retract_solenoid": tail,
    }


def parse_record(tokens: list[str]) -> CadComponent | CadWire:
    """Parse one raw record token run into a CadComponent or CadWire."""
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
        params = _cylinder_params(type_parts, tail)
    else:
        flags = tokens[2:10]
        x, y = _to_float(tokens[10]), _to_float(tokens[11])
        bx, by = _to_float(tokens[14]), _to_float(tokens[15])
        w, h = _to_float(tokens[16]), _to_float(tokens[17])
        net1 = _to_int(tokens[23]) if n > 23 else 0
        net2, tail = _split_tail(tokens[24]) if n > 24 else (0, "")
        params = {}
        if type_code == "10066":  # TON: label, IN/Q, time base + preset
            part = lambda i: type_parts[i].strip() if len(type_parts) > i else ""
            params = {"in": part(3), "q": part(4), "time_base": part(5), "preset": part(6)}
        elif type_code in PLC_CODES:
            params = {"ip": tail}

    return CadComponent(
        rec_id=rec_id,
        type_code=type_code,
        label=label,
        pin_labels=pin_labels,
        flags=flags,
        x=x,
        y=y,
        x2=0.0,  # non-wire (x2, y2) is stale drag residue — always ignored
        y2=0.0,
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
# Union-find electrical netlist extractor
# ---------------------------------------------------------------------------

class _UnionFind:
    __slots__ = ("parent",)

    def __init__(self) -> None:
        self.parent: dict[tuple[float, float], tuple[float, float]] = {}

    def find(self, p: tuple[float, float]) -> tuple[float, float]:
        parent = self.parent
        if p not in parent:
            parent[p] = p
            return p
        root = p
        while parent[root] != root:
            root = parent[root]
        while parent[p] != root:
            parent[p], p = root, parent[p]
        return root

    def union(self, a: tuple[float, float], b: tuple[float, float]) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def _point_on_segment(
    p: tuple[float, float],
    a: tuple[float, float],
    b: tuple[float, float],
    eps: float = 1e-6,
) -> bool:
    """True when point ``p`` lies on the closed segment ``a-b``."""
    (px, py), (ax, ay), (bx, by) = p, a, b
    cross = (bx - ax) * (py - ay) - (by - ay) * (px - ax)
    if abs(cross) > eps:
        return False
    dot = (px - ax) * (bx - ax) + (py - ay) * (by - ay)
    seg_len = (bx - ax) ** 2 + (by - ay) ** 2
    if seg_len <= eps:
        return abs(px - ax) <= eps and abs(py - ay) <= eps
    return -eps <= dot <= seg_len + eps


def _wires_touching(point: tuple[float, float], wires: list[CadWire]) -> list[CadWire]:
    return [w for w in wires if _point_on_segment(point, (w.x, w.y), (w.x2, w.y2))]


def component_pins(comp: CadComponent) -> list[tuple[float, float, str]]:
    """Exact pin map ``(dx, dy, name)`` for a component, relative to ``(x, y)``.

    Offsets are verified against all 2,371 corpus wire segments. Pneumatic
    cylinders have NO wire pins (they bind to solenoids by tag subfields, not
    geometry). Unmapped codes expose only their anchor point.
    """
    if comp.type_code in CYLINDER_CODES:
        return []
    if comp.type_code in PLC_CODES:
        if comp.type_code == "10203" and (comp.w, comp.h) != (165.0, 141.0):
            return _s71200_pins(comp.w)
        return PLC_PIN_MAPS[comp.type_code]
    pins = PIN_OFFSETS.get(comp.type_code)
    if pins:
        return pins
    return [(0.0, 0.0, "1")]


def extract_netlist(
    components: list[CadComponent], wires: list[CadWire]
) -> tuple[list[CadNet], list[LintFinding]]:
    """Union-find netlist over wire endpoints, junctions, and exact pin geometry.

    The file-declared ``net1``/``net2`` ids are used as a secondary cross-check
    because un-simulated gate-to-coil wires can carry ``net_id = 0``.
    """
    uf = _UnionFind()
    wire_list = [w for w in wires if not w.is_junction]
    junctions = [w for w in wires if w.is_junction]

    for w in wire_list:
        uf.union((w.x, w.y), (w.x2, w.y2))

    for j in junctions:
        jp = (j.x, j.y)
        for w in _wires_touching(jp, wire_list):
            uf.union(jp, (w.x, w.y))

    # pin point -> list of (component, pin_name)
    pin_map: dict[tuple[float, float], list[tuple[CadComponent, str]]] = {}
    for comp in components:
        for dx, dy, name in component_pins(comp):
            pin = (comp.x + dx, comp.y + dy)
            touching = _wires_touching(pin, wire_list) or _wires_touching(pin, junctions)
            if not touching:
                continue
            pin_map.setdefault(pin, []).append((comp, name))
            for w in touching:
                uf.union(pin, (w.x, w.y))

    # Group by root
    groups: dict[tuple[float, float], dict[str, object]] = {}
    for w in wire_list:
        root = uf.find((w.x, w.y))
        group = groups.setdefault(root, {"points": set(), "wires": []})
        group["points"].update({(w.x, w.y), (w.x2, w.y2)})
        group["wires"].append(w)
    for pin, entries in pin_map.items():
        root = uf.find(pin)
        group = groups.setdefault(root, {"points": set(), "wires": []})
        group["points"].add(pin)
        pins = group.setdefault("pins", [])
        for comp, name in entries:
            pins.append(
                {
                    "rec_id": comp.rec_id,
                    "type_code": comp.type_code,
                    "label": comp.label,
                    "family": comp.family,
                    "pin": name,
                    "point": [pin[0], pin[1]],
                }
            )

    nets: list[CadNet] = []
    findings: list[LintFinding] = []
    for group in groups.values():
        g_wires = group["wires"]
        g_pins = group.get("pins", [])
        declared = sorted({w.net_id for w in g_wires if w.net_id})
        rail = ""
        for pin in g_pins:
            if pin.get("family") == "rail" and pin.get("pin") in RAIL_PIN_NAMES:
                rail = str(pin["pin"])
                break
        if not declared:
            anon = [w for w in g_wires if not w.net_id]
            if anon:
                findings.append(
                    LintFinding(
                        code="CIM005",
                        severity="info",
                        message=(
                            f"{len(anon)} wire(s) with net_id=0 recovered via "
                            "geometry (un-simulated gate-to-coil connection)"
                        ),
                    )
                )
        elif len(declared) > 1:
            findings.append(
                LintFinding(
                    code="CIM003",
                    severity="info",
                    message=(
                        f"geometric net merges declared net ids {declared} "
                        "(junction / shared pin geometry)"
                    ),
                )
            )
        nets.append(
            CadNet(
                net_id=declared[0] if len(declared) == 1 else 0,
                name=rail or (f"N{declared[0]}" if len(declared) == 1 else ""),
                points=sorted(group["points"]),
                wire_ids=sorted(w.rec_id for w in g_wires),
                pins=g_pins,
                declared_ids=declared,
                rail=rail,
            )
        )

    # Declared-id split across distinct geometric nets
    declared_groups: dict[int, set[int]] = {}
    for idx, net in enumerate(nets):
        for did in net.declared_ids:
            declared_groups.setdefault(did, set()).add(idx)
    for did, idxs in sorted(declared_groups.items()):
        if len(idxs) > 1:
            findings.append(
                LintFinding(
                    code="CIM004",
                    severity="warning",
                    message=(
                        f"declared net id {did} is split across {len(idxs)} "
                        "disconnected geometric nets"
                    ),
                )
            )

    nets.sort(
        key=lambda n: (
            n.rail == "",
            n.name,
            n.net_id,
            n.points[0] if n.points else (0, 0),
        )
    )
    return nets, findings


# ---------------------------------------------------------------------------
# Stream parsing entry point
# ---------------------------------------------------------------------------

def parse_stream(name: str, data: bytes | str) -> ProjectDossier:
    """Parse one CADe_SIMU stream (cp1252 bytes or already-decoded text)."""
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

    seen_ids: set[int] = set()
    records = tokenize_records(body)
    if len(records) > MAX_RECORDS:
        from open_cimu.limits import LimitExceededError

        raise LimitExceededError("MAX_RECORDS", len(records), MAX_RECORDS)

    for tokens in records:
        rec_id = _to_int(tokens[0]) if tokens else 0
        if len(tokens) < 25 or "#" not in (tokens[1] if len(tokens) > 1 else ""):
            dossier.findings.append(
                LintFinding(
                    code="CIM002",
                    severity="warning",
                    message=f"truncated or malformed record ({len(tokens)} tokens)",
                    rec_id=rec_id,
                )
            )
            continue
        if rec_id in seen_ids:
            dossier.findings.append(
                LintFinding(
                    code="CIM008",
                    severity="info",
                    message="duplicate record id",
                    rec_id=rec_id,
                )
            )
        seen_ids.add(rec_id)
        item = parse_record(tokens)
        if isinstance(item, CadWire):
            dossier.wires.append(item)
        else:
            if not item.mapped:
                dossier.findings.append(
                    LintFinding(
                        code="CIM001",
                        severity="warning",
                        message=(
                            f"unmapped type code {item.type_code} "
                            "(geometry, label, and nets preserved)"
                        ),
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
    "PIN_OFFSETS",
    "PLC_PIN_MAPS",
    "RAIL_PIN_NAMES",
    "TYPE_CATALOG",
    "WIRE_ROLES",
    "component_pins",
    "extract_netlist",
    "parse_record",
    "parse_stream",
    "parse_trailer",
    "tokenize_records",
]
