"""Tests for IEC 61131-3 LAD/FBD SVG lowering (logic_svg.py)."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from open_cimu.logic_svg import (
    HEADER_HEIGHT,
    MIN_LAD_WIDTH,
    And,
    Const,
    Not,
    Or,
    Ton,
    Var,
    parse_expression,
    render_logic_svgs,
    render_rung_fbd_svg,
    render_rung_lad_svg,
)
from open_cimu.model import RungEquation


def _eq(label: str, expr: str, kind: str = "=", solved: bool = True) -> RungEquation:
    return RungEquation(coil_label=label, coil_kind=kind, expression=expr, st=f"{label} := {expr};", solved=solved)


def test_parse_expression_ast_forms() -> None:
    assert parse_expression("S1") == Var("S1")
    assert parse_expression("TRUE") == Const(True)
    assert parse_expression("FALSE") == Const(False)
    assert parse_expression("NOT S1") == Not(Var("S1"))
    assert parse_expression("A AND B") == And((Var("A"), Var("B")))
    assert parse_expression("A OR B AND C") == Or((Var("A"), And((Var("B"), Var("C")))))
    assert parse_expression("(A OR B) AND NOT C") == And((Or((Var("A"), Var("B"))), Not(Var("C"))))
    assert parse_expression("TON(T1, IN=S1 AND S2, PT=5s)") == Ton(
        instance="T1",
        in_expr=And((Var("S1"), Var("S2"))),
        pt="5s",
    )
    # Malformed or empty expressions fall back safely to Var
    assert isinstance(parse_expression("A AND ("), Var)
    assert parse_expression("") == Var("?")


def test_lad_svg_contract_and_xml_validity() -> None:
    eq = _eq("Q1", "(S1 OR K1) AND NOT S2", kind="S")
    svg = render_rung_lad_svg(eq, rung_index=1)
    root = ET.fromstring(svg)
    assert "logic-svg" in root.attrib["class"]
    assert "lad-svg" in root.attrib["class"]
    assert float(root.attrib["width"]) >= MIN_LAD_WIDTH
    assert float(root.attrib["height"]) > HEADER_HEIGHT
    assert root.attrib["viewBox"].startswith("0 0 ")
    # Header strip and LAD pill present
    assert f'height="{HEADER_HEIGHT}"' in svg
    assert ">LAD<" in svg
    assert "Rung 1" in svg
    # Coil uses curved <path> arcs and modifier S (never literal () text)
    assert "<path " in svg
    assert "(S)" not in svg
    assert "()" not in svg
    assert ">S<" in svg


def test_lad_svg_wide_class_triggered_above_1600() -> None:
    long_expr = " AND ".join(f"X{i}" for i in range(18))
    svg = render_rung_lad_svg(_eq("Q99", long_expr, kind="R"), rung_index=2)
    root = ET.fromstring(svg)
    assert float(root.attrib["width"]) > 1600
    assert "wide-svg" in root.attrib["class"]


def test_lad_svg_ton_box_renders_and_parses() -> None:
    svg = render_rung_lad_svg(_eq("K1", "TON(T1, IN=I0.0, PT=3s)"), rung_index=1, theme="dark")
    ET.fromstring(svg)
    assert ">TON<" in svg
    assert ">T1<" in svg
    assert ">IN<" in svg
    assert ">Q<" in svg
    assert ">3s<" in svg


def test_fbd_svg_contract_bubble_and_no_redundant_gates() -> None:
    # Single negated var: NO 1-input gate, uses <circle> bubble, no "NOT " text
    svg_single = render_rung_fbd_svg(_eq("Q1", "NOT I0.0", kind="="), rung_index=1)
    root = ET.fromstring(svg_single)
    assert "fbd-svg" in root.attrib["class"]
    assert ">FBD<" in svg_single
    assert "<circle " in svg_single
    assert "NOT " not in svg_single
    assert ">&amp;<" not in svg_single
    assert ">&gt;=1<" not in svg_single
    assert ">=<" in svg_single

    # Multi-input AND/OR emits shaded-header gates
    svg_multi = render_rung_fbd_svg(_eq("Q2", "(A OR B) AND NOT C", kind="R"), rung_index=2)
    ET.fromstring(svg_multi)
    assert ">&amp;<" in svg_multi
    assert ">&gt;=1<" in svg_multi
    assert "<circle " in svg_multi
    assert ">R<" in svg_multi


def test_html_escaping_in_svg_text() -> None:
    eq = _eq('Q<1>&"A"', 'I<0>&"B"', kind="=")
    lad = render_rung_lad_svg(eq, rung_index=1)
    fbd = render_rung_fbd_svg(eq, rung_index=1)
    ET.fromstring(lad)
    ET.fromstring(fbd)
    assert "&lt;1&gt;&amp;&quot;A&quot;" in lad
    assert "&lt;0&gt;&amp;&quot;B&quot;" in fbd


def test_render_logic_svgs_skips_unsolved() -> None:
    eqs = [_eq("Q1", "S1", solved=True), _eq("Q2", "S2", solved=False)]
    assert len(render_logic_svgs(eqs, mode="lad")) == 1
    assert len(render_logic_svgs(eqs, mode="fbd")) == 1
