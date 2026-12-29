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
