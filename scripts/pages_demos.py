"""Synthetic CADe_SIMU stream builders for the GitHub Pages demos."""

from __future__ import annotations


def _component(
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
    if flags is None:
        flags = ["0"] * 8
    toks = [
        str(rec_id),
        f"{code}#{label}{extra}",
        *flags,
        str(x),
        str(y),
        str(x2),
        str(y2),
        str(bx),
        str(by),
        str(w),
        str(h),
        "0",
        "0",
        "0",
        "1",
        "0",
        str(net1),
        f"{net2}#{tail}",
    ]
    return "*".join(toks)


def _cylinder(
    rec_id: int,
    code: str,
    *,
    label: str = "",
    extra: str = "",
    x: int = 0,
    y: int = 0,
    bx: int = 0,
    by: int = 0,
    w: int = 0,
    h: int = 0,
    tail: str = "",
    valve_code: str = "6",
) -> str:
    toks = [
        str(rec_id),
        f"{code}#{label}{extra}",
        *["0"] * 9,
        str(x),
        str(y),
        "0",
        "0",
        str(bx),
        str(by),
        str(w),
        str(h),
        valve_code,
        "0",
        "0",
        "1",
        "0",
        "0",
        f"0#{tail}",
    ]
    return "*".join(toks)


def _wire(rec_id: int, *, x: int, y: int, x2: int, y2: int, net: int = 0) -> str:
    toks = [
        str(rec_id),
        "4018##########",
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


def _build_stream(
    records: list[str],
    *,
    width: int = 400,
    height: int = 260,
    date: str = "29-Dec-2026",
    title: str = "DEMO PROJECT",
) -> str:
    body = "*".join(records)
    title_fields = [" ", " ", " ", " ", " ", " ", date, "1", "1", title, *["1"] * 14]
    titleblock = "*".join(title_fields)
    return (
        f"CADe_SIMU*{body}*$$$*1*1*1*2*3*0*1*0*0*{width}*{height}"
        f"&&&*{titleblock}***$$$&&&"
    )


def build_demo_latch_logo() -> str:
    """Synthetic stop/start seal-in ladder rung with LOGO! PLC I/O wiring."""
    return _build_stream(
        [
            _component(1, "3008", label="-X", extra="#########", x=20, y=20, bx=-12, by=-9, w=6, h=3),
            _component(2, "8000", label="START", extra="##13#14######", x=40, y=20, bx=-18, by=-3, w=6, h=15),
            _component(3, "8004", label="STOP", extra="##11#12######", x=70, y=20, bx=-18, by=-3, w=6, h=15),
            _component(
                4, "10202", label="PLC1", extra="#########",
                x=36, y=51, bx=-3, by=-3, w=87, h=105, tail="192.168.0.10",
            ),
            _component(5, "9008", label="LAMP1", extra="##X1#X2######", x=48, y=180, bx=-15, by=-3, w=9, h=15),
            _component(6, "3009", label="-X", extra="#########", x=54, y=140, bx=-12, by=-9, w=6, h=3),
            # Wiring field devices to PLC1 I1/I2 and Q1
            _wire(7, x=20, y=20, x2=70, y2=20, net=1),
            _wire(8, x=40, y=32, x2=60, y2=32, net=2),
            _wire(9, x=60, y=32, x2=60, y2=51, net=2),
            _wire(10, x=70, y=32, x2=66, y2=32, net=3),
            _wire(11, x=66, y=32, x2=66, y2=51, net=3),
            _wire(12, x=48, y=153, x2=48, y2=180, net=4),
            _wire(13, x=54, y=153, x2=54, y2=140, net=5),
            # Seal-in ladder rung: +24V -> (START OR Q1) -> STOP(NC) -> Q1 -> 0V
            _component(14, "3008", label="-X", extra="#########", x=160, y=50, bx=-12, by=-9, w=6, h=3),
            _component(15, "10050", label="I1", extra="#########", x=180, y=50, bx=-3, by=-9, w=15, h=9),
            _component(16, "10050", label="Q1", extra="#########", x=180, y=70, bx=-3, by=-9, w=15, h=9),
            _component(17, "10051", label="I2", extra="#########", x=220, y=50, bx=-3, by=-9, w=15, h=9),
            _component(18, "10060", label="Q1", extra="#########", x=260, y=50, bx=-3, by=-9, w=15, h=9),
            _component(19, "3009", label="-X", extra="#########", x=284, y=50, bx=-12, by=-9, w=6, h=3),
            _wire(20, x=160, y=50, x2=180, y2=50, net=10),
            _wire(21, x=160, y=50, x2=160, y2=70, net=10),
            _wire(22, x=160, y=70, x2=180, y2=70, net=10),
            _wire(23, x=192, y=50, x2=206, y2=50, net=11),
            _wire(24, x=192, y=70, x2=206, y2=70, net=11),
            _wire(25, x=206, y=50, x2=206, y2=70, net=11),
            _wire(26, x=206, y=50, x2=220, y2=50, net=11),
            _wire(27, x=232, y=50, x2=260, y2=50, net=12),
            _wire(28, x=272, y=50, x2=284, y2=50, net=13),
        ],
        width=340,
        height=220,
        title="DEMO LATCH LOGO",
    )


def build_demo_two_cylinder_ab() -> str:
    """Synthetic two-cylinder pneumatic sequence station (A+ B+ A- B-)."""
    return _build_stream(
        [
            _component(1, "3008", label="-X", extra="#########", x=20, y=20, bx=-12, by=-9, w=6, h=3),
            _component(2, "8000", label="CYCLE", extra="##13#14######", x=40, y=20, bx=-18, by=-3, w=6, h=15),
            _component(3, "8012", label="-a0", extra="##13#14######", x=65, y=20, bx=-18, by=-3, w=6, h=15),
            _component(4, "8012", label="-a1", extra="##13#14######", x=90, y=20, bx=-18, by=-3, w=6, h=15),
            _component(5, "8012", label="-b0", extra="##13#14######", x=115, y=20, bx=-18, by=-3, w=6, h=15),
            _component(6, "8012", label="-b1", extra="##13#14######", x=140, y=20, bx=-18, by=-3, w=6, h=15),
            _cylinder(
                7, "10501", label="-A", extra="##50#50#-a0##-a1#-a0##-a1#ev1",
                x=200, y=60, bx=-18, by=-9, w=69, h=57, tail="ev2",
            ),
            _cylinder(
                8, "10501", label="-B", extra="##50#50#-b0##-b1#-b0##-b1#ev3",
                x=300, y=60, bx=-18, by=-9, w=69, h=57, tail="ev4",
            ),
            _component(9, "9003", label="ev1", extra="##A1#A2######", x=40, y=160, bx=-15, by=-3, w=9, h=15),
            _component(10, "9003", label="ev2", extra="##A1#A2######", x=70, y=160, bx=-15, by=-3, w=9, h=15),
            _component(11, "9003", label="ev3", extra="##A1#A2######", x=100, y=160, bx=-15, by=-3, w=9, h=15),
            _component(12, "9003", label="ev4", extra="##A1#A2######", x=130, y=160, bx=-15, by=-3, w=9, h=15),
            # Four simple ladder rungs driving ev1..ev4
            _component(13, "3008", label="-X", extra="#########", x=190, y=140, bx=-12, by=-9, w=6, h=3),
            _component(14, "10050", label="CYCLE", extra="#########", x=210, y=140, bx=-3, by=-9, w=15, h=9),
            _component(15, "10050", label="-a0", extra="#########", x=240, y=140, bx=-3, by=-9, w=15, h=9),
            _component(16, "10060", label="ev1", extra="#########", x=280, y=140, bx=-3, by=-9, w=15, h=9),
            _component(17, "3009", label="-X", extra="#########", x=304, y=140, bx=-12, by=-9, w=6, h=3),
            _wire(18, x=190, y=140, x2=210, y2=140, net=1),
            _wire(19, x=222, y=140, x2=240, y2=140, net=2),
            _wire(20, x=252, y=140, x2=280, y2=140, net=3),
            _wire(21, x=292, y=140, x2=304, y2=140, net=4),
            _component(22, "3008", label="-X", extra="#########", x=190, y=165, bx=-12, by=-9, w=6, h=3),
            _component(23, "10050", label="-a1", extra="#########", x=210, y=165, bx=-3, by=-9, w=15, h=9),
            _component(24, "10060", label="ev3", extra="#########", x=280, y=165, bx=-3, by=-9, w=15, h=9),
            _component(25, "3009", label="-X", extra="#########", x=304, y=165, bx=-12, by=-9, w=6, h=3),
            _wire(26, x=190, y=165, x2=210, y2=165, net=5),
            _wire(27, x=222, y=165, x2=280, y2=165, net=6),
            _wire(28, x=292, y=165, x2=304, y2=165, net=7),
            _component(29, "3008", label="-X", extra="#########", x=190, y=190, bx=-12, by=-9, w=6, h=3),
            _component(30, "10050", label="-b1", extra="#########", x=210, y=190, bx=-3, by=-9, w=15, h=9),
            _component(31, "10060", label="ev2", extra="#########", x=280, y=190, bx=-3, by=-9, w=15, h=9),
            _component(32, "3009", label="-X", extra="#########", x=304, y=190, bx=-12, by=-9, w=6, h=3),
            _wire(33, x=190, y=190, x2=210, y2=190, net=8),
            _wire(34, x=222, y=190, x2=280, y2=190, net=9),
            _wire(35, x=292, y=190, x2=304, y2=190, net=10),
            _component(36, "3008", label="-X", extra="#########", x=190, y=215, bx=-12, by=-9, w=6, h=3),
            _component(37, "10050", label="-a0", extra="#########", x=210, y=215, bx=-3, by=-9, w=15, h=9),
            _component(38, "10050", label="-b1", extra="#########", x=240, y=215, bx=-3, by=-9, w=15, h=9),
            _component(39, "10060", label="ev4", extra="#########", x=280, y=215, bx=-3, by=-9, w=15, h=9),
            _component(40, "3009", label="-X", extra="#########", x=304, y=215, bx=-12, by=-9, w=6, h=3),
            _wire(41, x=190, y=215, x2=210, y2=215, net=11),
            _wire(42, x=222, y=215, x2=240, y2=215, net=12),
            _wire(43, x=252, y=215, x2=280, y2=215, net=13),
            _wire(44, x=292, y=215, x2=304, y2=215, net=14),
        ],
        width=400,
        height=240,
        title="DEMO TWO CYLINDER AB",
    )


DEMOS = [
    ("Demo_Latch_LOGO.cad", "demo_latch_logo.html", "Latch + LOGO! PLC", build_demo_latch_logo),
    (
        "Demo_Two_Cylinder_AB.cad",
        "demo_two_cylinder_ab.html",
        "Two-Cylinder A/B Sequence",
        build_demo_two_cylinder_ab,
    ),
]
