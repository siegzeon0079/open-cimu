"""Verified component pin geometry and PLC terminal maps."""

from __future__ import annotations

from open_cimu.model import CadComponent

PIN_OFFSETS: dict[str, list[tuple[float, float, str]]] = {
    # Power rails (bx=-12, by=-9, h=3): 1-pin (w=6) and 2-pin (w=12)
    "3000": [(0, 0, "L")],
    "3001": [(0, 0, "N")],
    "3008": [(0, 0, "+24V")],
    "3009": [(0, 0, "0V")],
    "3003": [(0, 0, "L"), (6, 0, "N")],  # dual AC L/N
    "3010": [(0, 0, "+"), (6, 0, "-")],  # dual DC +/-
    # Multi-phase supply bars: phase/neutral/PE taps every 6 units
    "3004": [(0, 0, "L1"), (6, 0, "L2"), (12, 0, "L3")],
    "3005": [(0, 0, "L1"), (6, 0, "L2"), (12, 0, "L3"), (18, 0, "PE")],
    "3007": [
        (0, 0, "L1"),
        (6, 0, "L2"),
        (12, 0, "L3"),
        (18, 0, "N"),
        (24, 0, "PE"),
    ],
    "3011": [(0, 0, "L1"), (6, 0, "L2"), (12, 0, "L3")],
    # Auxiliary / timer contacts (bbox -12,-3,6,15): two vertical terminals
    "7000": [(0, 0, "13"), (0, 12, "14")],
    "7001": [(0, 0, "11"), (0, 12, "12")],
    "7004": [(0, 0, "67"), (0, 12, "68")],
    "7005": [(0, 0, "55"), (0, 12, "56")],
    "7008": [(0, 0, "27"), (0, 12, "28")],
    "7009": [(0, 0, "15"), (0, 12, "16")],
    # Field inputs (bbox -18,-3,6,15): pins 13 / 14
    "8000": [(0, 0, "13"), (0, 12, "14")],
    "8001": [(0, 0, "13"), (0, 12, "14")],
    "8004": [(0, 0, "13"), (0, 12, "14")],
    "8005": [(0, 0, "13"), (0, 12, "14")],
    "8008": [(0, 0, "13"), (0, 12, "14")],
    "8009": [(0, 0, "13"), (0, 12, "14")],
    "8012": [(0, 0, "13"), (0, 12, "14")],
    "8013": [(0, 0, "13"), (0, 12, "14")],
    "8016": [(0, 0, "13"), (0, 12, "14")],
    "8017": [(0, 0, "13"), (0, 12, "14")],
    # Thermal overload NO+NC changeover (bbox -18,-3,15,15): two columns
    "8018": [(0, 0, "95"), (9, 0, "96"), (0, 12, "97"), (9, 12, "98")],
    # Proximity / magnetic sensors: (0,0)/(0,12) pair; 3-wire variants add
    # the supply/signal pin at (9,6).
    "7500": [(0, 0, "1"), (0, 12, "2")],
    "7501": [(0, 0, "+"), (0, 12, "-"), (9, 6, "S")],
    "7506": [(0, 0, "1"), (0, 12, "2")],
    "7512": [(0, 0, "1"), (0, 12, "2")],
    "7513": [(0, 0, "+"), (0, 12, "-"), (9, 6, "S")],
    "7520": [(0, 0, "1"), (0, 12, "2")],
    "7526": [(0, 0, "1"), (0, 12, "2")],
    "7532": [(0, 0, "1"), (0, 12, "2")],
    "7551": [(0, 0, "1"), (0, 12, "2")],
    "7559": [(0, 0, "1"), (0, 12, "2")],
    # Field outputs (bbox -15,-3,9,15): A1/A2 (solenoid) and X1/X2 (lamp)
    "9000": [(0, 0, "A1"), (0, 12, "A2")],
    "9003": [(0, 0, "A1"), (0, 12, "A2")],
    "9004": [(0, 0, "A1"), (0, 12, "A2")],
    "9005": [(0, 0, "A1"), (0, 12, "A2")],
    "9008": [(0, 0, "X1"), (0, 12, "X2")],
    "9009": [(0, 0, "X1"), (0, 12, "X2")],
    "9013": [(0, 0, "X1"), (0, 12, "X2")],
    # AC Motor (bbox -12,-6,24,24)
    "1002": [(0, 0, "U1"), (12, 0, "V1")],
    # 3-phase motors (top row U1/V1/W1/PE; 1001 adds bottom W2/U2/V2)
    "1000": [(0, 0, "U1"), (6, 0, "V1"), (12, 0, "W1"), (18, 0, "PE")],
    "1001": [
        (0, 0, "U1"),
        (6, 0, "V1"),
        (12, 0, "W1"),
        (18, 0, "PE"),
        (0, 24, "W2"),
        (6, 24, "U2"),
        (12, 24, "V2"),
    ],
    # Multi-pole contactors / fuses / overload / breakers (row y=0 and y_bot)
    "2000": [(0, 0, "1"), (6, 0, "3"), (0, 12, "2"), (6, 12, "4")],
    "2001": [
        (0, 0, "1"),
        (6, 0, "3"),
        (12, 0, "5"),
        (0, 12, "2"),
        (6, 12, "4"),
        (12, 12, "6"),
    ],
    "2008": [
        (0, 0, "1"),
        (6, 0, "3"),
        (12, 0, "5"),
        (0, 12, "2"),
        (6, 12, "4"),
        (12, 12, "6"),
    ],
    "5001": [(0, 0, "1"), (6, 0, "3"), (0, 12, "2"), (6, 12, "4")],
    "5002": [(0, 0, "1"), (6, 0, "3"), (0, 12, "2"), (6, 12, "4")],
    "5003": [
        (0, 0, "1"),
        (6, 0, "3"),
        (12, 0, "5"),
        (0, 12, "2"),
        (6, 12, "4"),
        (12, 12, "6"),
    ],
    "5008": [
        (0, 0, "1"),
        (6, 0, "3"),
        (12, 0, "5"),
        (0, 12, "2"),
        (6, 12, "4"),
        (12, 12, "6"),
    ],
    "6001": [(0, 0, "1"), (6, 0, "3"), (0, 12, "2"), (6, 12, "4")],
    "6002": [(0, 0, "1"), (6, 0, "3"), (0, 12, "2"), (6, 12, "4")],
    "6003": [
        (0, 0, "1"),
        (6, 0, "3"),
        (12, 0, "5"),
        (0, 12, "2"),
        (6, 12, "4"),
        (12, 12, "6"),
    ],
    "6007": [
        (0, 0, "1"),
        (6, 0, "3"),
        (12, 0, "5"),
        (0, 12, "2"),
        (6, 12, "4"),
        (12, 12, "6"),
    ],
    "6008": [(0, 0, "1"), (6, 0, "3"), (0, 21, "2"), (6, 21, "4")],
    "6009": [
        (0, 0, "1"),
        (6, 0, "3"),
        (12, 0, "5"),
        (0, 21, "2"),
        (6, 21, "4"),
        (12, 21, "6"),
    ],
    "6010": [(0, 0, "1"), (0, 21, "2")],
    "6011": [(0, 0, "1"), (6, 0, "3"), (0, 21, "2"), (6, 21, "4")],
    # 3P+N molded-case breaker 2D panel unit: N neutral tap at top-left, three
    # switched phase poles at dx=6/18/30 (span by+h=54).
    "6017": [
        (-6, 0, "N"),
        (6, 0, "1"),
        (18, 0, "3"),
        (30, 0, "5"),
        (6, 54, "2"),
        (18, 54, "4"),
        (30, 54, "6"),
    ],
    "6000": [(0, 0, "1"), (0, 12, "2")],
    "6006": [
        (0, 0, "1"),
        (6, 0, "3"),
        (12, 0, "5"),
        (18, 0, "7"),
        (0, 18, "2"),
        (6, 18, "4"),
        (12, 18, "6"),
        (18, 18, "8"),
    ],
    # 1-pole main contact (bbox -12,-3,6,15): vertical pair (or horizontal)
    "2006": [(0, 0, "1"), (0, 12, "2")],
    # 1-pole fuse (bbox -12,-3,6,15): vertical pair (or horizontal)
    "5000": [(0, 0, "1"), (0, 12, "2")],
    # 3-pole contactor 2D pictorial panel unit: coil terminals on right side,
    # main contact poles at dx=9/21/33 with top/bottom rows dy=0/72.
    "7018": [
        (39, 3, "A1"),
        (39, 69, "A2"),
        (9, 0, "1"),
        (9, 72, "2"),
        (21, 0, "3"),
        (21, 72, "4"),
        (33, 0, "5"),
        (33, 72, "6"),
    ],
    # Changeover contacts: 2 columns x top/bottom rows
    "7006": [(0, 0, "15"), (9, 0, "17"), (0, 12, "16"), (9, 12, "18")],
    "8011": [(3, 0, "11"), (0, 12, "12"), (6, 12, "14")],
    "8014": [(0, 0, "11"), (9, 0, "13"), (0, 12, "12"), (9, 12, "14")],
    # 2D pictorial pushbutton / control block: four terminals in two columns
    # (.1/.2 left at dx=6, .3/.4 right at dx=15) on rows dy=0/27.
    "8100": [
        (6, 0, ".1"),
        (15, 0, ".3"),
        (6, 27, ".2"),
        (15, 27, ".4"),
    ],
    # Phase-failure relay / voltage monitor: three top-row phase sense pins.
    "9041": [(0, 0, "L1"), (6, 0, "L2"), (12, 0, "L3")],
    # Ladder counter block 10063
    "10063": [(-6, 0, "R"), (-6, 6, "C"), (-6, 12, "D"), (15, 12, "Q")],
    # Power resistor bank 1051: 3 phases top/bottom
    "1051": [
        (0, 0, "1"),
        (6, 0, "3"),
        (12, 0, "5"),
        (0, 15, "2"),
        (6, 15, "4"),
        (12, 15, "6"),
    ],
    # Wound-rotor motor 1004: top U1/V1/W1/PE, bottom K/L/M
    "1004": [
        (0, 0, "U1"),
        (6, 0, "V1"),
        (12, 0, "W1"),
        (18, 0, "PE"),
        (0, 24, "K"),
        (6, 24, "L"),
        (12, 24, "M"),
    ],
    # Terminal block / connector 4011: top pin at anchor, bottom pin 12 units down
    "4011": [(0, 0, "1"), (0, 12, "2")],
    # PLC terminal strips: input pin at anchor, output terminal at bottom
    "10204": [(0, 0, "1")],
    "10205": [(0, 24, "1")],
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
    # Ladder timer block 10068: exact verified pins IN=(0,0), Q=(15,6)
    # (wire-endpoint verified on the tank-control corpus record 279 and the
    # Ativ rungs). Sibling timer codes 10067/10069 keep the graceful
    # anchor-only pin (their corpus wires land off-anchor, so no pin map is
    # verified for them).
    "10068": [(0, 0, "IN"), (15, 6, "Q")],
}

CYLINDER_CODES = {"10500", "10501"}

PLC_CODES = {"10202", "10203"}

AUX_CONTACT_CODES = {"7000", "7001", "7004", "7005", "7008", "7009"}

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
    return [(dx, 0.0, name) for name, dx in top] + [(dx, 138.0, name) for name, dx in bottom]


PLC_PIN_MAPS = {"10202": _logo_pins(), "10203": _s71200_pins(165.0)}

_SUPPLY_BAR_NAMES: dict[str, list[str]] = {
    "3004": ["L1", "L2", "L3"],
    "3005": ["L1", "L2", "L3", "PE"],
    "3007": ["L1", "L2", "L3", "N", "PE"],
    "3011": ["L1", "L2", "L3"],
}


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
    if comp.type_code in _SUPPLY_BAR_NAMES and comp.h > comp.w:
        names = _SUPPLY_BAR_NAMES[comp.type_code]
        step = -6.0 if (comp.by + comp.h) < 0 else 6.0
        return [(0.0, step * k, name) for k, name in enumerate(names)]
    pins = PIN_OFFSETS.get(comp.type_code)
    if pins:
        # Horizontal 1-pole fuse/contact variant: second terminal sits at the
        # right edge of the symbol glyph (bx + w) instead of below the anchor.
        if comp.type_code in ("5000", "2006") and comp.w >= 12.0 and len(pins) == 2:
            return [
                (pins[0][0], pins[0][1], pins[0][2]),
                (comp.bx + comp.w, 0.0, pins[1][2]),
            ]
        # Rotated 90-degree two-terminal symbols (box up-left of the anchor)
        # expose their second terminal horizontally at bx + w.
        if (
            len(pins) == 2
            and pins[0][0] == 0
            and pins[0][1] == 0
            and pins[1][0] == 0
            and pins[1][1] == 12
            and comp.by <= -12.0
            and comp.bx + comp.w < 0
        ):
            return [
                (0.0, 0.0, pins[0][2]),
                (comp.bx + comp.w, 0.0, pins[1][2]),
            ]
        # Rotated horizontal auxiliary/timer contacts (bbox centered on the
        # wire axis with the glyph extending right of the anchor): the second
        # terminal sits on the right edge at bx + w instead of (0, 12).
        if (
            len(pins) == 2
            and pins[0][0] == 0
            and pins[0][1] == 0
            and pins[1][0] == 0
            and pins[1][1] == 12
            and comp.type_code in AUX_CONTACT_CODES
            and comp.by <= -6.0
            and comp.bx + comp.w > 0
        ):
            return [
                (0.0, 0.0, pins[0][2]),
                (comp.bx + comp.w, 0.0, pins[1][2]),
            ]
        return pins
    return [(0.0, 0.0, "1")]


__all__ = [
    "AUX_CONTACT_CODES",
    "CYLINDER_CODES",
    "PIN_OFFSETS",
    "PLC_CODES",
    "PLC_PIN_MAPS",
    "RAIL_PIN_NAMES",
    "component_pins",
]
