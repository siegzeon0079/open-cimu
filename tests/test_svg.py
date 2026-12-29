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
