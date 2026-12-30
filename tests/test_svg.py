"""SVG schematic rendering tests (XML validity, glyphs, themes)."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from helpers import (
    build_stream,
    component,
    cylinder,
    junction,
    latching_project,
    wire,
)

from open_cimu.parser_cad import parse_stream
from open_cimu.render_svg import render_sheet_svg


def _svg(records, **kw):
    dossier = parse_stream("sheet.cad", build_stream(records, **kw))
    return dossier, render_sheet_svg(dossier)


def test_svg_is_valid_xml_with_numeric_geometry() -> None:
    _dossier, svg = _svg([component(1, "10050", label="K1")], width=279, height=210)
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    for attr in ("width", "height", "viewBox"):
        assert attr in root.attrib
    # 279x210 units * scale 4 + margins + 44px header banner
    assert float(root.attrib["width"]) == 279 * 4 + 32
    assert float(root.attrib["height"]) == 210 * 4 + 32 + 44


def test_svg_contains_header_banner_and_sheet_frame() -> None:
    _, svg = _svg([component(1, "10050", label="K1")])
    assert 'class="hdr-band"' in svg
    assert 'class="sheet-frame"' in svg
    assert "CADe_SIMU" in svg


def test_svg_header_banner_wrapped_in_svg_hdr_group() -> None:
    _, svg = _svg([component(1, "10050", label="K1")])
    assert '<g class="svg-hdr">' in svg
    root = ET.fromstring(svg)
    ns = "{http://www.w3.org/2000/svg}"
    groups = [g for g in root.iter(ns + "g") if g.get("class") == "svg-hdr"]
    assert len(groups) == 1  # exactly one header group per sheet
    hdr = groups[0]
    classes = {c.get("class") for c in hdr.iter()}
    assert "hdr-band" in classes  # 44px title strip
    assert "hdr-pill" in classes  # CADe_SIMU pill
    assert "hdr-div" in classes  # bottom divider line
    assert "CADe_SIMU" in [t.text for t in hdr.iter(ns + "text")]
    # sheet frame stays OUTSIDE the croppable header group
    frame = [r for r in root.iter(ns + "rect") if r.get("class") == "sheet-frame"]
    assert len(frame) == 1
    assert frame[0].get("y") == "60.0"  # HEADER_H(44) + MARGIN(16)


def test_svg_wires_junctions_and_rail_colors() -> None:
    records = [
        component(1, "3008", label="-X", extra="#########", x=20, y=10),
        wire(2, x=20, y=10, x2=50, y2=10, net=1),
        junction(3, x=35, y=10, net=1),
        wire(4, x=35, y=10, x2=35, y2=40, net=1),
        wire(5, x=0, y=60, x2=30, y2=60, net=6, code="4000"),  # AC phase wire
        wire(6, x=0, y=70, x2=30, y2=70, net=7, code="4009"),  # AC neutral wire
    ]
    _, svg = _svg(records)
    assert svg.count('class="rail-24v"') >= 1  # color-coded +24V rail
    assert 'class="junction"' in svg
    assert svg.count("<line") >= 4
    assert 'class="wire-l"' in svg  # 4000 phase wire color-coded
    assert 'class="wire-n"' in svg  # 4009 neutral wire color-coded


def test_svg_contact_coil_and_pushbutton_glyphs() -> None:
    records = [
        component(1, "10050", label="I1", x=30, y=10, bx=-3, by=-9, w=15, h=9),
        component(2, "10060", label="Q1", x=80, y=10, bx=-3, by=-9, w=15, h=9),
        component(3, "8000", label="S1", extra="##13#14######", x=40, y=40, bx=-18, by=-3, w=6, h=15),
        component(4, "8012", label="A1", extra="##13#14######", x=60, y=40, bx=-18, by=-3, w=6, h=15),
    ]
    _, svg = _svg(records)
    assert ">I1<" in svg and ">Q1<" in svg and ">S1<" in svg  # labels rendered
    assert svg.count('class="pin-dot"') >= 8  # pin dots on symbols
    assert 'class="act"' in svg  # actuator dashed line (pushbutton / limit switch)


def test_svg_set_reset_coil_modifiers() -> None:
    records = [
        component(1, "10061", label="Q1", x=30, y=10, bx=-3, by=-9, w=15, h=9),
        component(2, "10062", label="Q2", x=80, y=10, bx=-3, by=-9, w=15, h=9),
    ]
    _, svg = _svg(records)
    assert ">S<" in svg and ">R<" in svg
    assert 'class="sym-accent"' in svg


def test_svg_ton_gate_plc_and_cylinder_glyphs() -> None:
    records = [
        component(1, "10066", label="T1", extra="##IN#Q#0#3####", x=30, y=10, bx=-3, by=-9, w=21, h=15),
        component(2, "10000", label="U1", x=70, y=10, bx=-3, by=-9, w=21, h=15),
        component(3, "10010", label="U2", x=110, y=10, bx=-3, by=-9, w=21, h=15),
        component(4, "10202", label="LOGO", extra="#########", x=150, y=40, bx=-3, by=-3, w=87, h=105, tail="192.168.0.1"),
        component(5, "10203", label="PLC", extra="#########", x=260, y=40, bx=-3, by=-3, w=165, h=141, tail="10.0.0.2"),
        cylinder(6, "10500", label="A", x=380, y=40, bx=-21, by=-9, w=69, h=57, tail="-A-"),
        cylinder(7, "10501", label="B", x=380, y=120, bx=-18, by=-9, w=69, h=57, tail="ev2"),
        component(8, "1002", label="M1", extra="##U1#V1#PE#####", x=30, y=80, bx=-12, by=-6, w=24, h=24),
        component(9, "9003", label="EV1", extra="##A1#A2######", x=60, y=80, bx=-15, by=-3, w=9, h=15),
        component(10, "9008", label="H1", extra="##X1#X2#0#####", x=90, y=80, bx=-15, by=-3, w=9, h=15),
        component(11, "3003", label="-X", extra="#########", x=30, y=140, bx=-12, by=-9, w=12, h=3),
        component(12, "3010", label="-X", extra="#########", x=80, y=140, bx=-12, by=-9, w=12, h=3),
        # wire landing on the LOGO! I1 terminal = (150+24, 40) -> named pin tick
        wire(13, x=174, y=40, x2=174, y2=20, net=9),
    ]
    _, svg = _svg(records, width=500, height=300)
    for expect in (
        ">TON<", ">&amp;<", ">&gt;=1<", ">LOGO!<", ">S7-1200<", "192.168.0.1", ">M<",
        ">I1<", 'class="plc-pin"', ">L<", ">N<", ">+<", ">-<", ">-A-<", ">ev2<",
    ):
        assert expect in svg, expect
    assert svg.count('class="fn-box"') >= 4  # TON + gates + PLC modules


def test_svg_unmapped_fallback_bounding_box() -> None:
    records = [component(1, "77777", label="MYSTERY", x=30, y=10, bx=-4, by=-5, w=30, h=12)]
    _, svg = _svg(records)
    assert 'class="fallback"' in svg
    assert ">MYSTERY<" in svg
    assert ">#77777<" in svg


def test_svg_viewbox_expands_when_content_overflows_sheet() -> None:
    """v0.9.9/0.9.10: overflowing content grows the viewBox — a 14-unit right
    pad (label breathing room) and a 6-unit bottom pad, each only on its own
    overflowing axis — so schematics that exceed the sheet are never cropped."""
    records = [
        # box right edge lands at x=312 on a 279-wide sheet (overflow)
        component(1, "10050", label="K1", x=300, y=200, bx=-3, by=-9, w=15, h=9),
        # wire below the 210-tall sheet (overflow on the other axis)
        wire(2, x=0, y=250, x2=50, y2=250, net=1),
    ]
    _dossier, svg = _svg(records, width=279, height=210)
    root = ET.fromstring(svg)
    # eff_w = 312 + 14 right pad, eff_h = 250 + 6 bottom pad
    assert float(root.attrib["width"]) == (312 + 14) * 4 + 32
    assert float(root.attrib["height"]) == (250 + 6) * 4 + 32 + 44
    vb = [float(v) for v in root.attrib["viewBox"].split()]
    assert vb == [0.0, 0.0, (312 + 14) * 4 + 32, (250 + 6) * 4 + 32 + 44]
    # the sheet frame itself is drawn on the expanded bounds (no clipping)
    frame = [r for r in root.iter("{http://www.w3.org/2000/svg}rect") if r.get("class") == "sheet-frame"]
    assert len(frame) == 1
    assert float(frame[0].get("width")) == (312 + 14) * 4
    assert float(frame[0].get("height")) == (250 + 6) * 4


def test_svg_viewbox_unchanged_when_content_fits_sheet() -> None:
    """Content inside the declared sheet keeps byte-for-byte sheet geometry."""
    records = [
        component(1, "10050", label="K1", x=260, y=200, bx=-3, by=-9, w=15, h=9),
        wire(2, x=0, y=205, x2=50, y2=205, net=1),
    ]
    _, svg = _svg(records, width=279, height=210)
    root = ET.fromstring(svg)
    assert float(root.attrib["width"]) == 279 * 4 + 32  # no pad, no growth
    assert float(root.attrib["height"]) == 210 * 4 + 32 + 44


def test_svg_pe_wire_renders_dashed_pe_role() -> None:
    """4010 protective-earth wires render with the dedicated .wire-pe role."""
    records = [
        wire(1, x=10, y=10, x2=10, y2=40, net=5, code="4010"),
        wire(2, x=20, y=10, x2=30, y2=10, net=6, code="4018"),
    ]
    dossier, svg = _svg(records)
    assert 'class="wire-pe"' in svg
    assert ".wire-pe{" in svg and "stroke-dasharray:5 3" in svg
    # 4010 parses as a PE wire, not an unmapped component
    pe = [w for w in dossier.wires if w.type_code == "4010"]
    assert len(pe) == 1 and pe[0].role == "pe"


def test_svg_renders_all_new_iec_families_without_fallback() -> None:
    """Representative records of every v0.9.9 catalog family render crisp
    IEC glyphs (never the dashed fallback box) and parse as mapped codes."""
    records = [
        component(1, "1000", label="-M", extra="##U1#V1#W1#PE####", x=30, y=30, bx=-12, by=-6, w=24, h=24),
        component(2, "1001", label="M1", extra="##U1#V1#W1#PE#W2#U2#V2#", x=100, y=30, bx=-12, by=-6, w=24, h=27),
        component(3, "2001", label="KM1", extra="##1#3#5#2#4#6##", x=30, y=90, bx=-12, by=-3, w=18, h=15),
        component(4, "2006", label="KM1", extra="##1#2######", x=100, y=90, bx=-3, by=-6, w=15, h=12),
        component(5, "3005", label="-X", extra="#########", x=30, y=140, bx=-12, by=-9, w=24, h=3),
        component(6, "5000", label="F21", extra="##1#2######", x=30, y=170, bx=-3, by=-6, w=15, h=12),
        component(7, "5003", label="F1", extra="##1#3#5#2#4#6##", x=100, y=170, bx=-12, by=-3, w=18, h=15),
        component(8, "6007", label="F7", extra="##1#3#5#2#4#6##", x=170, y=170, bx=-15, by=-3, w=21, h=15),
        component(9, "7000", label="K1", extra="##13#14######", x=30, y=210, bx=-12, by=-3, w=6, h=15),
        component(10, "7004", label="T1", extra="##67#68######", x=60, y=210, bx=-12, by=-3, w=6, h=15),
        component(11, "7006", label="KT1", extra="##15#17#16#18####", x=90, y=210, bx=-15, by=-3, w=15, h=15),
        component(12, "8001", label="S0", extra="#Stop#11#12######", x=130, y=210, bx=-18, by=-3, w=6, h=15),
        component(13, "8017", label="F7", extra="##95#96######", x=160, y=210, bx=-18, by=-3, w=6, h=15),
        component(14, "9000", label="K1", extra="##A1#A2######", x=200, y=210, bx=-15, by=-3, w=9, h=15),
        component(15, "9004", label="T1", extra="##A1#A2#0#3####", x=230, y=210, bx=-15, by=-3, w=9, h=15),
        component(16, "9005", label="T4", extra="##A1#A2#0#6####", x=260, y=210, bx=-15, by=-3, w=9, h=15),
        # graphics / annotations: no glyph, no fallback box either
        component(17, "1", label="", extra="##########", x=10, y=10),
        component(18, "8", label="NOTE", extra="#########", x=10, y=15),
    ]
    dossier, svg = _svg(records, width=500, height=400)
    ET.fromstring(svg)
    assert 'class="fallback"' not in svg
    # mapped: none of the new codes raise the unmapped-code lint warning
    assert not [f for f in dossier.findings if f.code == "CIM001"]
    # representative glyph content per family
    for expect in (
        ">M<", ">3~<", ">U1<", ">PE<",  # motors
        ">KM1<", ">F1<", ">F7<",  # contactors / protection
        ">L1<", ">L2<", ">L3<",  # 3-phase rail
        ">K1<", ">T1<", ">KT1<", ">S0<",  # contacts / pushbutton
        ">95<", ">96<",  # thermal overload NC
        ">A1<", ">A2<",  # coils
        ">NOTE<",  # annotation text renders subtly
    ):
        assert expect in svg, expect


def test_svg_annotation_and_graphic_codes_skip_fallback_box() -> None:
    """Empty `0` graphic markers render nothing; annotations stay subtle."""
    records = [
        component(1, "8", label="", extra="### 0# 0# 0#", x=10, y=10),
        component(2, "1", label="0", extra="##########", x=10, y=20),
        component(3, "8", label="TITLE", extra="#########", x=10, y=30),
    ]
    dossier, svg = _svg(records)
    ET.fromstring(svg)
    assert 'class="fallback"' not in svg
    assert ">TITLE<" in svg
    # graphics / annotations are never flagged as unmapped electrical codes
    assert not [f for f in dossier.findings if f.code == "CIM001"]


def test_svg_motor_1001_bottom_terminal_row_is_w2_u2_v2() -> None:
    """v0.9.10: the star-delta motor bottom row renders W2/U2/V2 (the old
    off-by-one drew PE/W2/U2), so PE never duplicates below the top row."""
    records = [
        component(
            1, "1001", label="M1", extra="##U1#V1#W1#PE#W2#U2#V2#",
            x=100, y=30, bx=-12, by=-6, w=24, h=27,
        ),
    ]
    dossier, svg = _svg(records, width=500, height=400)
    ET.fromstring(svg)
    for expect in (">W2<", ">U2<", ">V2<"):
        assert expect in svg, expect
    # PE renders exactly once (top terminal row only)
    assert svg.count(">PE<") == 1
    assert not [f for f in dossier.findings if f.code == "CIM001"]


def test_svg_rail_placeholder_label_suppressed_on_ln_rails() -> None:
    """v0.9.10: the default `-X` placeholder label never renders on L/N
    rails (it collided with adjacent fuse labels); custom labels still do."""
    records = [
        component(1, "3000", label="-X", extra="#########", x=30, y=20, bx=-12, by=-9, w=6, h=3),
        component(2, "3001", label="-X", extra="#########", x=60, y=20, bx=-12, by=-9, w=6, h=3),
        component(3, "3000", label="L1", extra="#########", x=90, y=20, bx=-12, by=-9, w=6, h=3),
        component(4, "3001", label="", extra="#########", x=120, y=20, bx=-12, by=-9, w=6, h=3),
    ]
    _, svg = _svg(records)
    ET.fromstring(svg)
    assert ">-X<" not in svg  # placeholder suppressed on 3000/3001
    assert svg.count(">L1<") == 1  # custom non-placeholder label kept
    assert svg.count(">L<") >= 2 and svg.count(">N<") >= 2  # role text intact


def test_svg_rail_placeholder_label_suppressed_on_all_rail_codes() -> None:
    """v0.9.11: the `-X` placeholder never stamps over adjacent components
    on ANY rail code — DC +24V/0V rails, dual AC/DC rails, PE earth terminal,
    and the 3-phase supply bars alike."""
    records = [
        component(1, "3008", label="-X", extra="#########", x=20, y=20, bx=-12, by=-9, w=6, h=3),
        component(2, "3009", label="-X", extra="#########", x=50, y=20, bx=-12, by=-9, w=6, h=3),
        component(3, "3003", label="-X", extra="#########", x=80, y=20, bx=-12, by=-9, w=12, h=3),
        component(4, "3010", label="-X", extra="#########", x=120, y=20, bx=-12, by=-9, w=12, h=3),
        component(5, "3002", label="-X", extra="#########", x=160, y=20, bx=-12, by=-9, w=6, h=3),
        component(6, "3005", label="-X", extra="#########", x=30, y=60, bx=-12, by=-9, w=24, h=3),
        component(7, "3004", label="-X", extra="#########", x=90, y=60, bx=-12, by=-9, w=18, h=3),
        component(8, "3007", label="-X", extra="#########", x=150, y=60, bx=-12, by=-9, w=30, h=3),
        component(9, "3011", label="-X", extra="#########", x=210, y=60, bx=-12, by=-9, w=24, h=3),
    ]
    _, svg = _svg(records, width=279, height=210)
    ET.fromstring(svg)
    assert ">-X<" not in svg
    # role / terminal names stay intact on every rail code
    for expect in (">+24V<", ">0V<", ">L<", ">N<", ">PE<", ">L1<", ">L2<", ">L3<"):
        assert expect in svg, expect


def test_svg_cylinder_rod_expands_viewbox_near_right_edge() -> None:
    """v0.9.11: a cylinder whose barrel ends exactly at the sheet edge still
    extends the viewBox over its piston rod tip (plus the right pad) so the
    ISO 1219-1 rod is never clipped by the sheet frame."""
    records = [
        # barrel right edge = 250 - 19 + 48 = 279 = sheet width (fits exactly);
        # only the rod tip (279 + 48 * 0.45 = 300.6) overflows the sheet
        cylinder(1, "10501", label="B", x=250, y=40, bx=-19, by=-9, w=48, h=57, tail="ev2"),
    ]
    _, svg = _svg(records, width=279, height=210)
    root = ET.fromstring(svg)
    rod_tip = (250 - 19) + 48 * (1 + 0.45)
    assert rod_tip > 279  # the rod genuinely pokes past the sheet edge
    assert float(root.attrib["width"]) == (rod_tip + 14) * 4 + 32
    vb = [float(v) for v in root.attrib["viewBox"].split()]
    assert vb[2] == (rod_tip + 14) * 4 + 32
    # height axis untouched: the cylinder fits vertically
    assert float(root.attrib["height"]) == 210 * 4 + 32 + 44
    # ISO 1219-1 internals: piston head bar inside the barrel + rod line
    assert ">B<" in svg


def test_svg_plc_block_terminal_labels_inside_block() -> None:
    """v0.9.11: wired PLC terminals render their names (I1..I8, Q1..Q4, ...)
    along the top/bottom inner edges of the block, keyed by the sequential
    record idx (rec_id is not unique in real files)."""
    # rec_id 7 on the first record: idx 1 != rec_id 7 proves idx keying
    records = [
        component(7, "10202", label="LOGO", extra="#########", x=150, y=40, bx=-3, by=-3, w=87, h=105, tail="192.168.0.1"),
        # wire landing on the LOGO! I1 terminal = (150+24, 40) -> named pin tick
        wire(8, x=174, y=40, x2=174, y2=20, net=9),
    ]
    _, svg = _svg(records, width=279, height=210)
    root = ET.fromstring(svg)
    assert ">I1<" in svg
    assert 'class="plc-pin"' in svg  # terminal tick on the exact pin point
    # the I1 label sits INSIDE the fn-box vertical span (top inner edge)
    by0 = 44 + 16 + 4 * (40 - 3)
    by1 = 44 + 16 + 4 * (40 - 3 + 105)
    ns = "{http://www.w3.org/2000/svg}"
    labels = [t for t in root.iter(ns + "text") if t.text == "I1"]
    assert labels
    assert all(by0 < float(t.attrib["y"]) < by1 for t in labels)


def test_svg_new_v0911_codes_render_clean_iec_glyphs() -> None:
    """v0.9.11: representative records of every new catalog family render
    crisp IEC 60617 glyphs (never the dashed fallback box) and parse as
    mapped codes without unmapped-code lint warnings."""
    records = [
        component(1, "6009", label="QM1", extra="##1#3#5#2#4#6##", x=30, y=40, bx=-15, by=-3, w=21, h=15),
        component(2, "6008", label="F2", extra="##1#3#2#4##", x=90, y=40, bx=-12, by=-3, w=18, h=15),
        component(3, "8005", label="ES1", extra="##11#12######", x=150, y=40, bx=-18, by=-3, w=6, h=15),
        component(4, "8016", label="F7", extra="##97#98######", x=200, y=40, bx=-18, by=-3, w=6, h=15),
        component(5, "8018", label="F9", extra="##95#96#97#98####", x=250, y=40, bx=-18, by=-3, w=12, h=15),
        component(6, "8023", label="SB1", extra="#########", x=300, y=40, bx=-3, by=-3, w=6, h=6),
        component(7, "7512", label="B1", extra="##1#2######", x=340, y=40, bx=-9, by=-3, w=6, h=15),
        component(8, "3004", label="-X", extra="#########", x=30, y=150, bx=-12, by=-9, w=18, h=3),
        component(9, "3007", label="-X", extra="#########", x=90, y=150, bx=-12, by=-9, w=30, h=3),
        component(10, "9009", label="H1", extra="##X1#X2######", x=340, y=150, bx=-15, by=-3, w=9, h=15),
        component(11, "20000", label="", extra="#########", x=30, y=180),
    ]
    dossier, svg = _svg(records, width=500, height=400)
    ET.fromstring(svg)
    assert 'class="fallback"' not in svg
    # graphics / annotation markers never raise unmapped-code lint warnings
    assert not [f for f in dossier.findings if f.code == "CIM001"]
    # labels and terminal names render on the new glyphs
    for expect in (
        ">QM1<", ">F2<", ">ES1<", ">F7<", ">F9<", ">SB1<", ">B1<", ">H1<",
        ">97<", ">98<", ">95<", ">96<",  # thermal overload terminals
        ">L1<", ">L2<", ">L3<", ">N<", ">PE<",  # 3-phase supply rails
        ">X1<", ">X2<",  # pilot lamp terminals
    ):
        assert expect in svg, expect


def test_svg_iec_module_is_pure_presentation() -> None:
    """v0.9.10/0.9.11: the IEC symbol modules stay pure presentation —
    ``svg_iec`` may import only its split helper ``svg_iec_extra`` (power /
    protection and control / sensor glyphs), which itself imports nothing
    but ``xml.sax.saxutils`` — no solver, diagnostics, or cross-reference
    engines inside either module."""
    import ast
    import inspect
    from pathlib import Path

    import open_cimu.svg_iec as svg_iec_mod

    pkg_dir = Path(inspect.getsourcefile(svg_iec_mod)).parent
    banned = ("logic_solver", "plc_xref", "lint", "analysis", "pneumatic_seq", "label_xref", "bom")

    def imports_of(path: Path) -> set[str]:
        imported: set[str] = set()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)
        return imported

    src = Path(inspect.getsourcefile(svg_iec_mod))
    imported = imports_of(src)
    assert imported  # stdlib xml escaping + the split helper only
    for name in imported:
        if name.startswith("open_cimu"):
            assert name == "open_cimu.svg_iec_extra", name
            continue
        for mod in banned:
            assert mod not in name, name

    extra = pkg_dir / "svg_iec_extra.py"
    assert extra.exists()  # the split helper ships with the symbol module
    extra_imports = imports_of(extra)
    assert extra_imports <= {"__future__", "xml.sax.saxutils"}
    for name in extra_imports:
        for mod in banned:
            assert mod not in name, name


def test_svg_standalone_vs_embed_palette() -> None:
    records = [component(1, "10050", label="K1")]
    dossier = parse_stream("s.cad", build_stream(records))
    standalone = render_sheet_svg(dossier, embed=False)
    embed = render_sheet_svg(dossier, embed=True)
    assert ":root" in standalone  # static light fallbacks + dark media query
    assert "prefers-color-scheme" in standalone
    assert ":root" not in embed  # inherits dossier CSS custom properties
    ET.fromstring(standalone)
    ET.fromstring(embed)


def test_svg_escapes_label_markup() -> None:
    records = [component(1, "10050", label="<X>&'")]
    _, svg = _svg(records)
    assert "<X>" not in svg  # raw label markup never leaks into the SVG
    ET.fromstring(svg)


def test_latching_project_renders() -> None:
    dossier = parse_stream("latch.cad", latching_project())
    svg = render_sheet_svg(dossier)
    ET.fromstring(svg)
    for label in (">S1<", ">K1<", ">Q1<"):
        assert label in svg


# ---------------------------------------------------------------------------
# v0.9.14 terminal markers + left-edge viewBox padding
# ---------------------------------------------------------------------------

def test_svg_terminal_marker_4012_renders_label_without_fallback() -> None:
    """v0.9.14: 4012 terminal markers render a compact circle + label
    (Y1/13) and never the `#4012` dashed fallback box."""
    records = [
        component(1, "4012", label="Y1", extra="#########", x=150, y=132,
                  bx=-12, by=-3, w=3, h=3),
        component(2, "4012", label="13", extra="#########", x=189, y=132,
                  bx=-12, by=-3, w=3, h=3),
    ]
    dossier, svg = _svg(records, width=279, height=210)
    ET.fromstring(svg)
    assert ">Y1<" in svg and ">13<" in svg
    assert "#4012" not in svg
    assert 'class="fallback"' not in svg
    assert 'class="sym"' in svg
    assert not [f for f in dossier.findings if f.code == "CIM001"]


def test_svg_terminal_connector_markers_render_without_fallback() -> None:
    """v0.9.14: 4002/4003/4004/4011 companion markers map cleanly —
    4002 preserves its verified x2/y2 link endpoints, and 4002/4003/4004/4011
    draw terminal/connector geometry with labels and no fallback box."""
    records = [
        component(1, "4011", label="1", extra="#########", x=153, y=219,
                  bx=-12, by=-3, w=6, h=15),
        component(2, "4004", label="1", extra="#########", x=153, y=237,
                  bx=-3, by=-3, w=6, h=6),
        component(3, "4003", label="3", extra="#########", x=165, y=237,
                  bx=-6, by=-3, w=3, h=6),
        component(4, "4002", extra="##########", x=156, y=240, x2=162, y2=240, net1=1),
    ]
    dossier, svg = _svg(records, width=279, height=210)
    ET.fromstring(svg)
    assert 'class="fallback"' not in svg
    assert not [f for f in dossier.findings if f.code == "CIM001"]
    assert not [f for f in dossier.findings if f.code == "floating_pin"]
    # 4002 is a terminal-family link marker with both verified endpoints kept
    link = next(c for c in dossier.components if c.type_code == "4002")
    assert (link.x, link.y, link.x2, link.y2) == (156.0, 240.0, 162.0, 240.0)
    assert link.family == "terminal"
    # labels render on the 4011/4003/4004 connector markers and 4002 draws a line
    assert ">1<" in svg and ">3<" in svg
    assert '<line x1="' in svg and 'class="wire"' in svg


def test_svg_negative_x_content_expands_viewbox_left() -> None:
    """v0.9.14: negative-x content that would clip at the 0-origin viewBox
    expands `viewBox` min_x with a 6-unit left pad; fitting sheets keep their
    exact declared geometry byte-for-byte."""
    _, fitting = _svg([component(1, "10050", label="K1", x=30, y=10)])
    fit_root = ET.fromstring(fitting)
    assert fit_root.attrib["viewBox"].startswith("0 0 ")
    assert float(fit_root.attrib["width"]) == 400 * 4 + 32
    assert float(fit_root.attrib["height"]) == 400 * 4 + 32 + 44

    records = [wire(1, x=-10, y=20, x2=30, y2=20, net=1)]
    _, svg = _svg(records, width=279, height=210)
    root = ET.fromstring(svg)
    vb = [float(v) for v in root.attrib["viewBox"].split()]
    assert vb[0] < 0  # viewBox min_x shifted left to include negative content
    assert vb[1] == 0.0
    assert vb[2] == float(root.attrib["width"])
    base_right = 279 * 4 + 32
    assert abs((vb[0] + vb[2]) - base_right) < 1e-6  # right edge unchanged
    assert vb[2] > base_right  # expanded viewport width
    assert float(root.attrib["height"]) == 210 * 4 + 32 + 44  # y axis untouched


# ---------------------------------------------------------------------------
# v0.9.12 visual fixes + automation glyph families
# ---------------------------------------------------------------------------

def test_svg_20000_xxx_marker_suppressed_from_text_and_bounds() -> None:
    """v0.9.12: `20000` `XXX` placeholder markers render no text AND never
    inflate the sheet overflow bounds (stray bottom-left XXX markers no
    longer grow the viewBox height)."""
    records = [
        # stray XXX marker far below the 210-tall sheet (tank-control corpus
        # has one at (42, 486))
        component(1, "20000", label="XXX", extra="#########", x=42, y=486),
        component(2, "20000", label="", extra="#########", x=60, y=480),
    ]
    _, svg = _svg(records, width=279, height=210)
    root = ET.fromstring(svg)
    assert ">XXX<" not in svg  # placeholder text suppressed
    # no overflow: the sheet keeps its exact declared height
    assert float(root.attrib["height"]) == 210 * 4 + 32 + 44
    # a real annotation label still renders
    _, svg2 = _svg([component(1, "20000", label="SIM", extra="#########", x=30, y=30)])
    assert ">SIM<" in svg2


def test_svg_plc_terminal_labels_rotated_with_ip_inside_body() -> None:
    """v0.9.12: wired PLC terminal labels render rotated -90 vertically
    inside the top/bottom edges, and the module label + IP address sit in
    the mid-body, clear of both terminal label zones."""
    records = [
        component(1, "10203", label="PLC", extra="#########", x=60, y=40, bx=-3, by=-3, w=165, h=141,
                  tail="192.128.000.001"),
        # wires landing on the S7-1200 I0.0 (60+45, 40) and Q0.0 (60+87, 178)
        wire(2, x=105, y=40, x2=105, y2=20, net=9),
        wire(3, x=147, y=178, x2=147, y2=200, net=10),
    ]
    _, svg = _svg(records, width=279, height=210)
    root = ET.fromstring(svg)
    ns = "{http://www.w3.org/2000/svg}"
    by0 = 44 + 16 + 4 * (40 - 3)
    by1 = 44 + 16 + 4 * (40 - 3 + 141)
    # terminal labels are rotated -90 about their inner-edge anchors
    rotated = [t for t in root.iter(ns + "text") if (t.get("transform") or "").startswith("rotate(-90")]
    texts = {t.text: t for t in rotated}
    assert "I0.0" in texts and "Q0.0" in texts
    assert all(by0 < float(t.attrib["y"]) < by1 for t in rotated)
    # module label + IP inside the body, clear of the bottom terminal zone
    all_texts = {t.text: t for t in root.iter(ns + "text")}
    ip_y = float(all_texts["192.128.000.001"].attrib["y"])
    lbl_y = float(all_texts["PLC"].attrib["y"])
    assert by0 + 20 < lbl_y < ip_y < by1 - 24  # clear of bottom labels


def test_svg_supply_bar_phase_labels_sit_above_the_bar() -> None:
    """v0.9.12: `3005`/`3011` phase labels (L1/L2/L3/PE) sit cleanly above
    the rail bar so they never overlap the bus bar or vertical phase stubs."""
    records = [
        component(1, "3005", label="-X", extra="#########", x=30, y=60, bx=-12, by=-9, w=24, h=3),
        component(2, "3011", label="-X", extra="#########", x=120, y=60, bx=-12, by=-9, w=24, h=3),
    ]
    _, svg = _svg(records, width=279, height=210)
    root = ET.fromstring(svg)
    ns = "{http://www.w3.org/2000/svg}"
    # rail bar at y = py - 4 with 8px height; labels at py - 12 (above it)
    py = 44 + 16 + 4 * 60
    bars = [
        r for r in root.iter(ns + "rect")
        if r.get("class") == "sym" and float(r.get("y")) == py - 4
    ]
    assert len(bars) == 2  # 3005 + 3011 supply bars
    for name in ("L1", "L2", "L3", "PE"):
        labels = [t for t in root.iter(ns + "text") if t.text == name]
        assert labels, name
        for t in labels:
            assert float(t.attrib["y"]) == py - 12  # above the bar, not below


def test_svg_ladder_timer_10068_renders_in_q_and_preset() -> None:
    """v0.9.12: ladder timer `10068` (verified tank-control record 279:
    x=381, y=105, bx=-3, by=-9, bw=21, bh=15) renders its block name, IN/Q
    pin tags, and preset parameters — never the `#10068` fallback box."""
    records = [
        component(1, "10068", label="T1", extra="##IN#Q#3#5####", x=381, y=105, bx=-3, by=-9, w=21, h=15),
    ]
    dossier, svg = _svg(records, width=279, height=210)
    ET.fromstring(svg)
    assert ">T1<" in svg  # block name displayed
    assert ">IN<" in svg and ">Q<" in svg  # pin tags
    assert ">PT=5 TB=3<" in svg  # preset parameters (e.g. 3, 5)
    assert ">#10068<" not in svg  # never the unmapped-code fallback box
    assert 'class="fallback"' not in svg
    assert not [f for f in dossier.findings if f.code == "CIM001"]


def test_svg_new_v0912_codes_render_clean_automation_glyphs() -> None:
    """v0.9.12: representative records of every new catalog family (ladder
    timers/counter, motors, power equipment, GRAFCET, extra PLC blocks)
    render crisp glyphs — never the dashed fallback box — and parse as
    mapped codes without unmapped-code lint warnings."""
    records = [
        component(1, "10067", label="T1", extra="##IN#Q#0#2####", x=30, y=10, bx=-3, by=-9, w=21, h=15),
        component(2, "10069", label="T4", extra="##IN#Q#3#7#0#2,7#", x=70, y=10, bx=-3, by=-9, w=21, h=15),
        component(3, "10063", label="C1", extra="##R#C#D#Q#5#0##", x=110, y=10, bx=-3, by=-9, w=21, h=21),
        component(4, "1003", label="M1", extra="##U1#V1#W1#PE#U2#V2#W2#", x=30, y=60, bx=-12, by=-6, w=24, h=27),
        component(5, "1004", label="M2", extra="##U1#V1#W1#PE#K#L#M#", x=90, y=60, bx=-12, by=-6, w=24, h=27),
        component(6, "1006", label="M3", extra="##A1#A2#PE######", x=150, y=60, bx=-3, by=-12, w=24, h=15),
        component(7, "1007", label="M4", extra="##A1#A2#PE#F1#F2##", x=210, y=60, bx=-3, by=-12, w=24, h=15),
        component(8, "1051", label="RE", extra="##1#3#5#2#4#6##", x=270, y=60, bx=-12, by=-3, w=18, h=18),
        component(9, "1052", label="AT", extra="##1#4#7#2#5#8#3#6#9#", x=330, y=60, bx=0, by=-12, w=-3, h=18),
        component(10, "1053", label="G1", extra="##1#3#5#2#4#6#PE#", x=30, y=130, bx=-12, by=-3, w=21, h=27),
        component(11, "1054", label="G2", extra="##L1#N#PE#U#V#W#PE#", x=90, y=130, bx=-12, by=-3, w=24, h=33),
        component(12, "1055", label="G3", extra="##L1#L2#L3#PE#U#V#W#PE#", x=150, y=130, bx=-12, by=-3, w=24, h=33),
        component(13, "1057", label="G4", extra="##L1#N#PE#M1#M2######", x=210, y=130, bx=-12, by=-3, w=18, h=33),
        component(14, "1058", label="G5", extra="##L1#N#PE#M1#M2#F1#F2##", x=270, y=130, bx=-12, by=-3, w=24, h=33),
        component(15, "1061", label="G6", extra="##RA#RC#IN#V#+#+#AI#0V#", x=330, y=130, bx=-12, by=-3, w=39, h=36, tail="50-230"),
        component(16, "10100", label="0", extra="#########", x=30, y=200, bx=-6, by=-3, w=12, h=15),
        component(17, "10101", label="1", extra="#########", x=30, y=230, bx=-6, by=-3, w=12, h=15),
        component(18, "10102", label="", extra="#########", x=30, y=260, bx=-6, by=-3, w=24, h=9, tail="START"),
        component(19, "10103", label="A+", extra="#########", x=80, y=200, bx=-3, by=-12, w=21, h=6),
        component(20, "10106", label="", extra="#########", x=30, y=290),
        component(21, "10108", label="1", extra="#########", x=80, y=230, bx=-3, by=-12, w=3, h=3),
        component(22, "10204", label="I0.1", extra="#########", x=150, y=200, bx=-12, by=-3, w=12, h=27),
        component(23, "10205", label="Q0.1", extra="#########", x=200, y=200, bx=-12, by=-3, w=12, h=27),
        component(24, "10206", label="-CLP", extra="#########", x=150, y=250, bx=-12, by=-3, w=30, h=27, tail="192.128.0.1"),
    ]
    dossier, svg = _svg(records, width=500, height=400)
    ET.fromstring(svg)
    assert 'class="fallback"' not in svg
    assert not [f for f in dossier.findings if f.code == "CIM001"]
    # representative glyph content per family
    for expect in (
        ">T1<", ">IN<", ">Q<",  # ladder timers
        ">C1<", ">PV=5 CV=0<",  # counter
        ">M<", ">G<",  # motors / generators
        ">0<", ">A+<", ">START<",  # GRAFCET step / action / transition
        ">DI<", ">DQ<", ">PLC<", "192.128.0.1",  # extra PLC blocks
        ">CTRL<",  # drive controller
    ):
        assert expect in svg, expect


def test_svg_automation_module_is_pure_presentation() -> None:
    """v0.9.12: the automation glyph module stays pure presentation — it
    imports nothing but ``xml.sax.saxutils`` (plus ``__future__``), so no
    solver, diagnostics, or cross-reference engines can leak into it."""
    import ast
    import inspect
    from pathlib import Path

    import open_cimu.svg_automation as automation_mod

    src = Path(inspect.getsourcefile(automation_mod))
    imported: set[str] = set()
    for node in ast.walk(ast.parse(src.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    assert imported  # stdlib xml escaping only
    assert imported <= {"__future__", "xml.sax.saxutils"}, imported


def test_svg_last_8_real_schematic_codes_render_clean_glyphs() -> None:
    """v0.9.16: the final 8 corpus-real codes render crisp IEC / 2D panel
    glyphs (never the dashed fallback box) and parse as mapped codes."""
    records = [
        component(1, "5001", label="F1", extra="##1#3#2#4######", x=30, y=30, bx=-12, by=-3, w=12, h=15),
        component(2, "5002", label="F2", extra="##1#3#2#4######", x=70, y=30, bx=-12, by=-3, w=12, h=15),
        component(3, "5008", label="F3", extra="##1#3#5#2#4#6##", x=110, y=30, bx=-15, by=-3, w=18, h=15),
        component(4, "6011", label="Q1", extra="##1#3#2#4######", x=150, y=30, bx=-21, by=-3, w=12, h=24),
        component(5, "6017", label="DJ", extra="##N#1#3#5#2#4#6#", x=30, y=90, bx=-12, by=-3, w=39, h=57),
        component(6, "7018", label="C1", extra="##A1#A2#1#2#3#4#5#6", x=110, y=90, bx=-12, by=-3, w=45, h=75),
        component(7, "8100", label="B0", extra="##.1#.3#.2#.4####", x=190, y=90, bx=-18, by=-3, w=21, h=30),
        component(8, "9041", label="RFF", extra="##L1#L2#L3#####", x=230, y=90, bx=-15, by=-3, w=18, h=15),
    ]
    dossier, svg = _svg(records, width=400, height=300)
    ET.fromstring(svg)
    assert 'class="fallback"' not in svg
    assert not [f for f in dossier.findings if f.code == "CIM001"]
    for expect in (">F1<", ">F2<", ">F3<", ">Q1<", ">DJ<", ">C1<", ">B0<", ">RFF<",
                   ">N<", ">A1<", ">A2<", ">L1<", ">L2<", ">L3<"):
        assert expect in svg, expect
