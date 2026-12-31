"""Record tokenization and component parsing for CADe_SIMU streams."""

from __future__ import annotations

from open_cimu.model import CadComponent, CadWire
from open_cimu.parser_cad_catalog import (
    CYLINDER_CODES,
    JUNCTION_CODE,
    PLC_CODES,
    TYPE_CATALOG,
    WIRE_CODES,
    WIRE_ROLES,
)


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


_KNOWN_LABEL_SLOT = 1  # type token part index holding the primary label

_VALVE_MODE_MAP = {
    "0": "monostable_3_2",
    "1": "monostable_5_2",
    "6": "bistable_5_2",
}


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


def _split_tail(token: str) -> tuple[int, str]:
    """Split a ``net2#extra`` token into (net2, tail_extra)."""
    if "#" in token:
        net2_s, tail = token.split("#", 1)
        return _to_int(net2_s), tail
    return _to_int(token), ""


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


__all__ = ["parse_record", "tokenize_records"]
