"""Synthetic English-only ASCII CADe_SIMU stream builders for the test suite.

No real corpus files are ever committed: these builders emit fully synthetic
streams that exercise the exact 25-token and 26-token record layouts.
"""

from __future__ import annotations


def component(
    rec_id: int,
    code: str,
    *,
    label: str = "",
    extra: str = "",
    flags: list[str] | None = None,
    x: int = 0,
    y: int = 0,
    x2: int = 0,
    y2: int = 0,
    bx: int = 0,
    by: int = 0,
    w: int = 0,
    h: int = 0,
    net1: int = 0,
    net2: int = 0,
    tail: str = "",
) -> str:
    """Standard 25-token record: [10..13]=x,y,x2,y2 [14..17]=bx,by,w,h [23]=net1 [24]=net2#tail."""
    if flags is None:
        flags = ["0"] * 8
    type_tok = f"{code}#{label}{extra}"
    mid = ["0", "0", "0", "1", "0"]  # tokens [18..22]
    toks = [
        str(rec_id),
        type_tok,
        *flags,
        str(x),
        str(y),
        str(x2),
        str(y2),
        str(bx),
        str(by),
        str(w),
        str(h),
        *mid,
        str(net1),
        f"{net2}#{tail}",
    ]
    return "*".join(toks)


def cylinder(
    rec_id: int,
    code: str,
    *,
    label: str = "",
    extra: str = "",
    flags: list[str] | None = None,
    x: int = 0,
    y: int = 0,
    x2: int = 0,
    y2: int = 0,
    bx: int = 0,
    by: int = 0,
    w: int = 0,
    h: int = 0,
    net1: int = 0,
    net2: int = 0,
    tail: str = "",
    valve_code: str | None = None,
) -> str:
    """Pneumatic 26-token record: 9 flags in [2..10], [11..14]=x,y,x2,y2, [15..18]=bx,by,w,h."""
    if flags is None:
        flags = ["0"] * 9
    type_tok = f"{code}#{label}{extra}"
    vcode = valve_code if valve_code is not None else ("6" if code == "10501" and tail and tail != "-A-" else "0")
    mid = [vcode, "0", "0", "1", "0"]  # tokens [19..23]
    toks = [
        str(rec_id),
        type_tok,
        *flags,
        str(x),
        str(y),
        str(x2),
        str(y2),
        str(bx),
        str(by),
        str(w),
        str(h),
        *mid,
        str(net1),
        f"{net2}#{tail}",
    ]
    return "*".join(toks)


def wire(
    rec_id: int,
    *,
    x: int,
    y: int,
    x2: int,
    y2: int,
    net: int = 0,
    code: str = "4018",
) -> str:
    """Wire segment record (4000/4009/4018/4019) with [23]=net1, [24]=net2#."""
    toks = [
        str(rec_id),
        f"{code}##########",
        *["0"] * 8,
        str(x),
        str(y),
        str(x2),
        str(y2),
        *["0"] * 9,
        str(net),
        "0#",
    ]
    return "*".join(toks)


def junction(rec_id: int, *, x: int, y: int, net: int = 0) -> str:
    """Junction dot record (4001): degenerate wire at a single point."""
    return wire(rec_id, x=x, y=y, x2=x, y2=y, net=net, code="4001")


def build_stream(
    records: list[str],
    *,
    width: int = 400,
    height: int = 400,
    date: str = "01-Jan-2026",
    title: str = "TEST PROJECT",
) -> str:
    """Assemble a full single-line CADe_SIMU stream with trailer and title block."""
    body = "*".join(records)
    title_fields = [
        " ",
        " ",
        " ",
        " ",
        " ",
        " ",
        date,
        "1",
        "1",
        title,
        *["1"] * 14,
    ]
    titleblock = "*".join(title_fields)
    return (
        f"CADe_SIMU*{body}*$$$*1*1*1*2*3*0*1*0*0*{width}*{height}"
        f"&&&*{titleblock}***$$$&&&"
    )


def latching_project() -> str:
    """A small synthetic stop/start station: +24V rail, pushbutton, contact, coil, 0V rail."""
    return build_stream(
        [
            component(1, "3008", label="-X", extra="#########", x=20, y=20, bx=-12, by=-9, w=6, h=3),
            component(2, "8000", label="S1", extra="##13#14######", x=40, y=36, bx=-18, by=-3, w=6, h=15, net1=1, net2=2),
            component(3, "10050", label="K1", extra="#########", x=70, y=48, bx=-3, by=-9, w=15, h=9, net1=2, net2=3),
            component(4, "10060", label="Q1", extra="#########", x=110, y=48, bx=-3, by=-9, w=15, h=9, net1=3, net2=4),
            component(5, "3009", label="-X", extra="#########", x=134, y=48, bx=-12, by=-9, w=6, h=3),
            wire(6, x=20, y=20, x2=20, y2=36, net=1),
            wire(7, x=20, y=36, x2=40, y2=36, net=1),
            wire(8, x=40, y=48, x2=70, y2=48, net=2),
            wire(9, x=82, y=48, x2=110, y2=48, net=3),
            wire(10, x=122, y=48, x2=134, y2=48, net=4),
        ]
    )


# ---------------------------------------------------------------------------
# Ladder / FBD solver fixtures (rail -> contacts -> coil -> 0V)
# ---------------------------------------------------------------------------

def series_rung() -> str:
    """+24V -> I1 -> I2 -> Q1 -> 0V (two contacts in series)."""
    return build_stream(
        [
            component(1, "3008", label="-X", extra="#########", x=10, y=10, bx=-12, by=-9, w=6, h=3),
            component(2, "10050", label="I1", extra="#########", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            component(3, "10050", label="I2", extra="#########", x=60, y=10, bx=-3, by=-9, w=15, h=9),
            component(4, "10060", label="Q1", extra="#########", x=100, y=10, bx=-3, by=-9, w=15, h=9),
            component(5, "3009", label="-X", extra="#########", x=120, y=10, bx=-12, by=-9, w=6, h=3),
            wire(6, x=10, y=10, x2=30, y2=10, net=1),
            wire(7, x=42, y=10, x2=60, y2=10, net=2),
            wire(8, x=72, y=10, x2=100, y2=10, net=3),
            wire(9, x=112, y=10, x2=120, y2=10, net=4),
        ]
    )


def seal_in_rung() -> str:
    """+24V -> (I1 OR Q1 feedback) -> Q1 coil -> 0V (classic seal-in branch)."""
    return build_stream(
        [
            component(1, "3008", label="-X", extra="#########", x=10, y=10, bx=-12, by=-9, w=6, h=3),
            component(2, "10050", label="I1", extra="#########", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            component(3, "10050", label="Q1", extra="#########", x=30, y=30, bx=-3, by=-9, w=15, h=9),
            component(4, "10060", label="Q1", extra="#########", x=100, y=10, bx=-3, by=-9, w=15, h=9),
            component(5, "3009", label="-X", extra="#########", x=124, y=10, bx=-12, by=-9, w=6, h=3),
            wire(6, x=10, y=10, x2=30, y2=10, net=1),
            wire(7, x=10, y=10, x2=10, y2=30, net=1),
            wire(8, x=10, y=30, x2=30, y2=30, net=1),
            wire(9, x=42, y=10, x2=60, y2=10, net=2),
            wire(10, x=42, y=30, x2=60, y2=30, net=2),
            wire(11, x=60, y=10, x2=60, y2=30, net=2),
            wire(12, x=60, y=10, x2=100, y2=10, net=2),
            wire(13, x=112, y=10, x2=124, y2=10, net=3),
        ]
    )


def nc_series_rung() -> str:
    """+24V -> I1 (NO) -> I2 (NC) -> Q1 -> 0V (NOT semantics)."""
    return build_stream(
        [
            component(1, "3008", label="-X", extra="#########", x=10, y=10, bx=-12, by=-9, w=6, h=3),
            component(2, "10050", label="I1", extra="#########", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            component(3, "10051", label="I2", extra="#########", x=60, y=10, bx=-3, by=-9, w=15, h=9),
            component(4, "10060", label="Q1", extra="#########", x=100, y=10, bx=-3, by=-9, w=15, h=9),
            component(5, "3009", label="-X", extra="#########", x=120, y=10, bx=-12, by=-9, w=6, h=3),
            wire(6, x=10, y=10, x2=30, y2=10, net=1),
            wire(7, x=42, y=10, x2=60, y2=10, net=2),
            wire(8, x=72, y=10, x2=100, y2=10, net=3),
            wire(9, x=112, y=10, x2=120, y2=10, net=4),
        ]
    )


def fbd_and_rung() -> str:
    """FBD: +24V -> I1, I2 contacts -> AND gate -> Q1 coil -> 0V."""
    return build_stream(
        [
            component(1, "3008", label="-X", extra="#########", x=10, y=10, bx=-12, by=-9, w=6, h=3),
            component(2, "10050", label="I1", extra="#########", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            component(3, "10050", label="I2", extra="#########", x=30, y=16, bx=-3, by=-9, w=15, h=9),
            component(4, "10000", label="U1", extra="#########", x=100, y=10, bx=-3, by=-9, w=21, h=15),
            component(5, "10060", label="Q1", extra="#########", x=140, y=16, bx=-3, by=-9, w=15, h=9),
            component(6, "3009", label="-X", extra="#########", x=164, y=16, bx=-12, by=-9, w=6, h=3),
            wire(7, x=10, y=10, x2=30, y2=10, net=1),
            wire(8, x=10, y=10, x2=10, y2=16, net=1),
            wire(9, x=10, y=16, x2=30, y2=16, net=1),
            wire(10, x=42, y=10, x2=100, y2=10, net=2),  # I1.R -> AND IN1
            wire(11, x=42, y=16, x2=100, y2=16, net=3),  # I2.R -> AND IN2
            wire(12, x=115, y=16, x2=140, y2=16, net=4),  # AND OUT -> coil L
            wire(13, x=152, y=16, x2=164, y2=16, net=5),
        ]
    )


def fbd_or_into_and_rung() -> str:
    """FBD nesting: +24V -> I1, I2 -> OR gate; I3 -> AND with the OR output -> Q1."""
    return build_stream(
        [
            component(1, "3008", label="-X", extra="#########", x=10, y=10, bx=-12, by=-9, w=6, h=3),
            component(2, "10050", label="I1", extra="#########", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            component(3, "10050", label="I2", extra="#########", x=30, y=16, bx=-3, by=-9, w=15, h=9),
            component(4, "10010", label="U2", extra="#########", x=60, y=10, bx=-3, by=-9, w=21, h=15),
            component(5, "10050", label="I3", extra="#########", x=30, y=40, bx=-3, by=-9, w=15, h=9),
            component(6, "10000", label="U1", extra="#########", x=100, y=40, bx=-3, by=-9, w=21, h=15),
            component(7, "10060", label="Q1", extra="#########", x=140, y=46, bx=-3, by=-9, w=15, h=9),
            component(8, "3009", label="-X", extra="#########", x=164, y=46, bx=-12, by=-9, w=6, h=3),
            wire(9, x=10, y=10, x2=30, y2=10, net=1),
            wire(10, x=10, y=10, x2=10, y2=16, net=1),
            wire(11, x=10, y=16, x2=30, y2=16, net=1),
            wire(12, x=10, y=16, x2=10, y2=40, net=1),
            wire(13, x=10, y=40, x2=30, y2=40, net=1),
            wire(14, x=42, y=10, x2=60, y2=10, net=2),  # I1 -> OR IN1
            wire(15, x=42, y=16, x2=60, y2=16, net=3),  # I2 -> OR IN2
            wire(16, x=75, y=16, x2=75, y2=46, net=4),  # OR OUT down
            wire(17, x=75, y=46, x2=100, y2=46, net=4),  # -> AND IN2
            wire(18, x=42, y=40, x2=100, y2=40, net=5),  # I3 -> AND IN1
            wire(19, x=115, y=46, x2=140, y2=46, net=6),  # AND OUT -> coil L
            wire(20, x=152, y=46, x2=164, y2=46, net=7),
        ]
    )


def ton_rung() -> str:
    """+24V -> I1 contact -> TON T1 (PT=3) -> Q1 coil -> 0V."""
    return build_stream(
        [
            component(1, "3008", label="-X", extra="#########", x=10, y=10, bx=-12, by=-9, w=6, h=3),
            component(2, "10050", label="I1", extra="#########", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            component(3, "10066", label="T1", extra="##IN#Q#0#3####", x=60, y=10, bx=-3, by=-9, w=21, h=15),
            component(4, "10060", label="Q1", extra="#########", x=100, y=16, bx=-3, by=-9, w=15, h=9),
            component(5, "3009", label="-X", extra="#########", x=124, y=16, bx=-12, by=-9, w=6, h=3),
            wire(6, x=10, y=10, x2=30, y2=10, net=1),
            wire(7, x=42, y=10, x2=60, y2=10, net=2),  # I1.R -> TON IN
            wire(8, x=75, y=16, x2=100, y2=16, net=3),  # TON Q -> coil L
            wire(9, x=112, y=16, x2=124, y2=16, net=4),
        ]
    )


def set_reset_rungs() -> str:
    """Two rungs: +24V -> I1 -> S(Q1); +24V -> I2 -> R(Q1)."""
    return build_stream(
        [
            component(1, "3008", label="-X", extra="#########", x=10, y=10, bx=-12, by=-9, w=6, h=3),
            component(2, "10050", label="I1", extra="#########", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            component(3, "10061", label="Q1", extra="#########", x=70, y=10, bx=-3, by=-9, w=15, h=9),
            component(4, "3009", label="-X", extra="#########", x=94, y=10, bx=-12, by=-9, w=6, h=3),
            component(5, "3008", label="-X", extra="#########", x=10, y=60, bx=-12, by=-9, w=6, h=3),
            component(6, "10050", label="I2", extra="#########", x=30, y=60, bx=-3, by=-9, w=15, h=9),
            component(7, "10062", label="Q1", extra="#########", x=70, y=60, bx=-3, by=-9, w=15, h=9),
            component(8, "3009", label="-X", extra="#########", x=94, y=60, bx=-12, by=-9, w=6, h=3),
            wire(9, x=10, y=10, x2=30, y2=10, net=1),
            wire(10, x=42, y=10, x2=70, y2=10, net=2),
            wire(11, x=82, y=10, x2=94, y2=10, net=3),
            wire(12, x=10, y=60, x2=30, y2=60, net=4),
            wire(13, x=42, y=60, x2=70, y2=60, net=5),
            wire(14, x=82, y=60, x2=94, y2=60, net=6),
        ]
    )


def duplicate_recid_rung() -> str:
    """Two contacts share rec_id 7 (copy-paste) — idx keying keeps them distinct."""
    return build_stream(
        [
            component(1, "3008", label="-X", extra="#########", x=10, y=10, bx=-12, by=-9, w=6, h=3),
            component(7, "10050", label="I1", extra="#########", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            component(7, "10050", label="I2", extra="#########", x=60, y=10, bx=-3, by=-9, w=15, h=9),
            component(4, "10060", label="Q1", extra="#########", x=100, y=10, bx=-3, by=-9, w=15, h=9),
            component(5, "3009", label="-X", extra="#########", x=120, y=10, bx=-12, by=-9, w=6, h=3),
            wire(6, x=10, y=10, x2=30, y2=10, net=1),
            wire(7, x=42, y=10, x2=60, y2=10, net=2),
            wire(7, x=72, y=10, x2=100, y2=10, net=3),
            wire(9, x=112, y=10, x2=120, y2=10, net=4),
        ]
    )


def cycle_rung() -> str:
    """Pure two-contact backfeed loop: the coil rung cannot solve (cycle guard)."""
    return build_stream(
        [
            component(1, "10050", label="A", extra="#########", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            component(2, "10050", label="B", extra="#########", x=60, y=10, bx=-3, by=-9, w=15, h=9),
            component(3, "10060", label="Q1", extra="#########", x=100, y=10, bx=-3, by=-9, w=15, h=9),
            wire(4, x=42, y=10, x2=60, y2=10, net=1),  # A.R -> B.L
            wire(5, x=72, y=10, x2=72, y2=30, net=2),  # B.R loops back...
            wire(6, x=72, y=30, x2=24, y2=30, net=2),
            wire(7, x=24, y=30, x2=30, y2=10, net=2),  # ...to A.L
            wire(8, x=60, y=10, x2=100, y2=10, net=1),  # coil on the A.R/B.L net
        ]
    )


def abutment_project() -> str:
    """Contact R pin abutting a coil L pin directly, with no connecting wire."""
    return build_stream(
        [
            component(1, "3008", label="-X", extra="#########", x=10, y=10, bx=-12, by=-9, w=6, h=3),
            component(2, "10050", label="I1", extra="#########", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            # coil anchor (x=42, y=10) coincides with the contact R pin (42, 10)
            component(3, "10060", label="Q1", extra="#########", x=42, y=10, bx=-3, by=-9, w=15, h=9),
            component(4, "3009", label="-X", extra="#########", x=66, y=10, bx=-12, by=-9, w=6, h=3),
            wire(5, x=10, y=10, x2=30, y2=10, net=1),  # rail -> I1.L
            wire(6, x=54, y=10, x2=66, y2=10, net=2),  # coil R -> 0V rail
        ]
    )


# ---------------------------------------------------------------------------
# PLC + pneumatic cross-reference fixture
# ---------------------------------------------------------------------------

def plc_pneumatic_project() -> str:
    """LOGO! module with wired I/Q terminals, solenoids, limit switches, cylinder A."""
    return build_stream(
        [
            # power rail feeding pushbutton + limit switch 13 pins
            component(1, "3008", label="-X", extra="#########", x=20, y=20, bx=-12, by=-9, w=6, h=3),
            # field inputs feeding LOGO I1..I3
            component(2, "8000", label="S1", extra="##13#14######", x=40, y=20, bx=-18, by=-3, w=6, h=15),
            component(3, "8012", label="-a0", extra="##13#14######", x=70, y=20, bx=-18, by=-3, w=6, h=15),
            component(4, "8012", label="-a1", extra="##13#14######", x=100, y=20, bx=-18, by=-3, w=6, h=15),
            # LOGO! module (bbox -3,-3,87,105): I1=(60,51) I2=(66,51) I3=(72,51);
            # Q1 pair=(48,153)/(54,153); Q2 pair=(66,153)/(72,153)
            component(5, "10202", label="LOGO", extra="#########", x=36, y=51, bx=-3, by=-3, w=87, h=105, tail="192.168.0.1"),
            # solenoids on Q1 / Q2
            component(6, "9003", label="ev1", extra="##A1#A2######", x=48, y=180, bx=-15, by=-3, w=9, h=15),
            component(7, "9003", label="ev2", extra="##A1#A2######", x=80, y=180, bx=-15, by=-3, w=9, h=15),
            component(8, "3009", label="-X", extra="#########", x=54, y=140, bx=-12, by=-9, w=6, h=3),
            # cylinder A: extend=ev1, retract=ev2, limits -a0/-a1
            cylinder(9, "10501", label="-A", extra="##50#50#-a0##-a1#-a0##-a1#ev1",
                     x=200, y=60, bx=-18, by=-9, w=69, h=57, tail="ev2"),
            # wiring: rail bus along y=20 (passes 13 pins at 40/70/100)
            wire(10, x=20, y=20, x2=100, y2=20, net=1),
            # S1.14 (40,32) -> I1 (60,51)
            wire(11, x=40, y=32, x2=60, y2=32, net=2),
            wire(12, x=60, y=32, x2=60, y2=51, net=2),
            # -a0.14 (70,32) -> I2 (66,51)
            wire(13, x=70, y=32, x2=66, y2=32, net=3),
            wire(14, x=66, y=32, x2=66, y2=51, net=3),
            # -a1.14 (100,32) -> I3 (72,51)
            wire(15, x=100, y=32, x2=100, y2=40, net=4),
            wire(16, x=100, y=40, x2=72, y2=40, net=4),
            wire(17, x=72, y=40, x2=72, y2=51, net=4),
            # Q1 pair: (48,153) -> ev1.A1 (48,180); (54,153) -> 0V rail (54,140)
            wire(18, x=48, y=153, x2=48, y2=180, net=5),
            wire(19, x=54, y=153, x2=54, y2=140, net=6),
            # Q2 pair: (72,153) -> ev2.A1 (80,180)
            wire(20, x=72, y=153, x2=80, y2=153, net=7),
            wire(21, x=80, y=153, x2=80, y2=180, net=7),
        ]
    )
