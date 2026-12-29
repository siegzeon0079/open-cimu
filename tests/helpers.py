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
) -> str:
    """Pneumatic 26-token record: 9 flags in [2..10], [11..14]=x,y,x2,y2, [15..18]=bx,by,w,h."""
    if flags is None:
        flags = ["0"] * 9
    type_tok = f"{code}#{label}{extra}"
    mid = ["0", "0", "0", "1", "0"]  # tokens [19..23]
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
