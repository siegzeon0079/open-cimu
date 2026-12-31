"""HTML dossier tests: CSP, tabs, EN/ES, payload, thin-renderer contract."""

from __future__ import annotations

import json
import re

from helpers import build_stream, component, latching_project, plc_pneumatic_project, wire

from open_cimu import __version__
from open_cimu.analysis import analyze_dossier
from open_cimu.parser_cad import parse_stream
from open_cimu.render_html import CSP_META, ES_MESSAGES, render_dossier_html

TAB_IDS = ["schematics", "components", "netlist", "plcio", "lint", "export"]


def _analyzed(stream: str, name: str = "fixture.cad"):
    return analyze_dossier(parse_stream(name, stream))


def test_dossier_has_csp_and_tabs() -> None:
    dossier = _analyzed(latching_project())
    html = render_dossier_html([dossier], "latch.cad")
    assert CSP_META in html
    for tab in TAB_IDS:
        assert f'data-tab="{tab}"' in html
    assert "default-src 'none'" in html


def test_dossier_concatenates_ordered_runtime_assets_inline() -> None:
    dossier = _analyzed(latching_project())
    html = render_dossier_html([dossier], "latch.cad")
    markers = (
        "var payload = JSON.parse",
        "function renderComponents()",
        "function exportFormat(format)",
        "function cropInlineSchematic(svgEl)",
    )
    positions = [html.index(marker) for marker in markers]
    assert positions == sorted(positions)
    assert '<script src="' not in html


def test_dossier_payload_is_parseable_json() -> None:
    dossier = _analyzed(latching_project())
    html = render_dossier_html([dossier], "latch.cad")
    match = re.search(
        r'<script type="application/json" id="cimu-data">(.*?)</script>', html, re.DOTALL
    )
    assert match
    payload = json.loads(match.group(1))
    assert payload["version"] == __version__
    sheet = payload["sheets"][0]
    assert sheet["summary"]["components"] == 5
    assert len(sheet["nets"]) >= 3
    # analysis results ride in the payload (rendered by the thin JS layer)
    assert sheet["equations"][0]["st"] == "Q1 := S1 AND K1;"
    assert "plc_io" in sheet and "pneumatic_links" in sheet
    assert "lint_findings" in sheet and "findings" in sheet
    # raw "<" never appears inside the JSON data block (script breakout defense)
    assert "<" not in match.group(1)


def test_dossier_payload_carries_plc_io_and_lint() -> None:
    dossier = _analyzed(plc_pneumatic_project())
    html = render_dossier_html([dossier], "pp.cad")
    match = re.search(
        r'<script type="application/json" id="cimu-data">(.*?)</script>', html, re.DOTALL
    )
    payload = json.loads(match.group(1))
    sheet = payload["sheets"][0]
    assert len(sheet["plc_io"]) == 5
    assert len(sheet["pneumatic_links"]) == 4
    lint_codes = {f["code"] for f in sheet["lint_findings"]}
    assert "wired_input_unused_in_logic" in lint_codes
    assert "wired_output_undriven_in_logic" in lint_codes


def test_dossier_renders_label_cross_reference_card() -> None:
    dossier = _analyzed(latching_project())
    html = render_dossier_html([dossier], "latch.cad")
    # Cross-Reference card in the PLC I/O tab (EN/ES localized title)
    assert "Label Cross-Reference" in html
    assert "Referencia cruzada" in html
    assert "xref-filter" in html  # client-side text filter (CSS + JS constructor)
    assert "connected labels" in html  # table column headers
    assert "Download xref.csv" in html and "Descargar xref.csv" in html
    # payload carries the xref rows for the thin JS layer
    match = re.search(
        r'<script type="application/json" id="cimu-data">(.*?)</script>', html, re.DOTALL
    )
    sheet = json.loads(match.group(1))["sheets"][0]
    labels = {x["label"] for x in sheet["xref"]}
    assert labels == {"-X", "S1", "K1", "Q1"}
    k1 = next(x for x in sheet["xref"] if x["label"] == "K1")
    assert k1["component_count"] == 1
    assert "S1" in k1["connected_labels"]


def test_dossier_inline_svg_and_theme_tokens() -> None:
    dossier = _analyzed(latching_project())
    html = render_dossier_html([dossier], "latch.cad")
    assert "<svg" in html  # inline schematic
    assert '[data-theme="dark"]' in html
    assert "--svg-wire" in html


def test_dossier_en_es_toggle_strings() -> None:
    dossier = _analyzed(latching_project())
    html = render_dossier_html([dossier], "latch.cad")
    assert 'id="lang-en"' in html and 'id="lang-es"' in html
    assert "Toggle Theme" in html
    assert "Cambiar tema" in html


def test_dossier_es_lint_message_templates() -> None:
    assert set(ES_MESSAGES) >= {
        "wired_input_unused_in_logic",
        "wired_output_undriven_in_logic",
        "logic_input_unwired_on_plc",
        "logic_output_unwired_on_plc",
        "duplicate_normal_coil",
        "case_mismatch_tags",
        "solenoid_shared_across_cylinders",
        "CIM001", "CIM008",
    }
    dossier = _analyzed(plc_pneumatic_project())
    html = render_dossier_html([dossier], "pp.cad")
    assert "ES_MESSAGES" in html  # templates embedded for the EN/ES toggle


def test_dossier_escapes_html_in_titles() -> None:
    records = [component(1, "10050", label="K1")]
    stream = build_stream(records, title="RIG <A> & B")
    dossier = _analyzed(stream)
    html = render_dossier_html([dossier], "esc.cad")
    assert "RIG &lt;A&gt; &amp; B" in html
    assert "RIG <A>" not in html


def test_dossier_multiple_sheets() -> None:
    d1 = _analyzed(build_stream([component(1, "10050", label="K1")]), "one.cad")
    d2 = _analyzed(build_stream([wire(2, x=0, y=0, x2=9, y2=9, net=1)]), "two.cad")
    html = render_dossier_html([d1, d2], "bundle.zip")
    assert html.count("<svg") == 2
    assert "one.cad" in html and "two.cad" in html


def test_renderer_has_no_analysis_logic() -> None:
    """Thin-presentation contract: render_html must not import solver/xref/lint."""
    import open_cimu.render_html as rh

    banned = ("logic_solver", "plc_xref", "lint", "analysis", "pneumatic_seq", "label_xref", "bom")
    with open(rh.__file__, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    for banned_module in banned:
        assert not any(
            banned_module in line and "import" in line for line in lines
        ), banned_module


def test_dossier_design_standard_sync_hooks() -> None:
    dossier = _analyzed(plc_pneumatic_project())
    html = render_dossier_html([dossier], "pp.cad")
    assert "html.embedded" in html
    assert "open-cimu-theme" in html
    assert "open-cimu-lang" in html
    assert "open-cimu-layout" in html
    assert "box-sizing: border-box" in html
    assert "min-height:67px" not in html
    assert "compact-shell" in html
    assert "kpi-grid" in html
    assert "cimu-layout" in html
    assert ".kpi-error" in html
    assert ".kpi-warning" in html
    assert ".kpi-info" in html
    assert "Lint Warnings" not in html
    assert "Lint Info" not in html
    assert "innerHTML" not in html
    assert "h1 { font-size:20px;" in html
    assert "footer { font-size:12px;" in html
    assert ".tab-panel { display:none; padding:0; }" in html
    assert ".logic-svg.lad-svg { width:100%; height:auto; }" in html
    assert "BOM Groups" in html
    assert "Xref" in html
    assert "--logic-hdr-bg:#E8EDF3;" in html
    assert "--logic-hdr-bg:#252B33;" in html
    assert "--logic-hdr-line:#CBD5E1;" in html
    assert "--logic-hdr-line:#38414D;" in html
    assert "box-sizing:border-box;" in html
    assert "saveSvgAsPng" in html
    assert "Save PNG" in html
    assert "open-cimu-export" in html
    assert "dossier-sub" in html
    header_match = re.search(r"<header>(.*?)</header>", html, re.DOTALL)
    assert header_match and 'id="kpis"' in header_match.group(1)


def test_dossier_embedded_detection_supports_frame_and_marker() -> None:
    html = render_dossier_html([_analyzed(latching_project())], "latch.cad")
    assert 'document.documentElement.dataset.embed === "1"' in html
    assert "window.self !== window.top" in html
    assert 'location.search.includes("embed=1")' in html
    assert "html.embedded .hdr-title" in html
    assert "html.embedded .sheet-select" in html
    assert 'class="sheet-select" aria-label="Sheet selector" hidden' in html


def test_dossier_schematic_canvas_parity() -> None:
    """v0.9.8: edge-to-edge schematic canvas, header crop, export toolbar."""
    dossier = _analyzed(latching_project())
    html = render_dossier_html([dossier], "latch.cad")
    # inline SVG header crop + export restore hooks in the thin JS layer
    assert "data-orig-viewbox" in html
    assert "cloneRestoredSvg" in html
    assert "copySvgAsPng" in html
    assert "downloadSvg" in html
    # schematic toolbar parity: zoom seg + copy/save/download (EN/ES)
    assert "Copy PNG" in html and "Copiar PNG" in html
    assert "Download SVG" in html and "Descargar SVG" in html
    assert "Guardar PNG" in html
    assert 'data-zoom-fit' in html and 'data-zoom-100' in html
    assert 'data-copy-sheet="0"' in html and 'data-dl-sheet="0"' in html
    # Fit mode fills the card width; 100% mode scrolls at natural scale
    assert ".sheet-body svg.cimu-sheet-svg { width:100%; height:auto; display:block; }" in html
    assert ".sheet-body.zoom-100 svg.cimu-sheet-svg { width:auto; max-width:none; height:auto; }" in html
    # single outer border: the inline .sheet-frame stroke is suppressed
    assert ".sheet-body svg.cimu-sheet-svg .sheet-frame { stroke:none; }" in html
    assert ".sheet-body { padding:0; overflow-x:auto; background:var(--svg-bg); }" in html
    # header banner group present in the emitted SVG (cropped inline, restored on export)
    assert '<g class="svg-hdr">' in html
    # zero innerHTML stays a hard contract
    assert "innerHTML" not in html


def test_dossier_svg_to_canvas_uses_csp_safe_data_url() -> None:
    """v0.9.9: PNG export feeds the SVG as a data: URL, not a blob: URL.

    The dossier CSP allows ``img-src data:`` only, so a blob:-backed
    ``Image`` silently fails and Save/Copy PNG die. ``svgToCanvas`` must
    inline the serialized SVG via ``encodeURIComponent`` and never call
    ``URL.createObjectURL``.
    """
    dossier = _analyzed(latching_project())
    html = render_dossier_html([dossier], "latch.cad")
    match = re.search(r"function svgToCanvas\(.*?\n  \}", html, re.DOTALL)
    assert match, "svgToCanvas not found in the inline JS"
    body = match.group(0)
    assert 'data:image/svg+xml;charset=utf-8," + encodeURIComponent(xml)' in body
    assert "createObjectURL" not in body
    assert "revokeObjectURL" not in body
    # Save PNG failure surfaces on the clicked button (EN/ES) instead of silence
    assert "Save failed" in html and "Fallo al guardar" in html


def test_plc_io_kpi_pill_matches_tab_count() -> None:
    """KPI pill and PLC I/O (N) tab badge both use the total row count."""
    stream = build_stream(
        [
            component(1, "10202", label="LOGO", extra="#########", x=36, y=51,
                      bx=-3, by=-3, w=87, h=105),
            component(2, "8000", label="S1", extra="##13#14######", x=40, y=20,
                      bx=-18, by=-3, w=6, h=15),
            wire(3, x=40, y=32, x2=60, y2=32, net=1),
            wire(4, x=60, y=32, x2=60, y2=51, net=1),
            # un-mapped I2 terminal: wired stub with no field device
            wire(5, x=66, y=51, x2=66, y2=70, net=2),
        ]
    )
    dossier = _analyzed(stream)
    assert len(dossier.plc_io) == 2
    assert sum(1 for ch in dossier.plc_io if ch.mapped) == 1
    html = render_dossier_html([dossier], "kpi.cad")
    match = re.search(
        r'<script type="application/json" id="cimu-data">(.*?)</script>', html, re.DOTALL
    )
    assert match
    sheet = json.loads(match.group(1))["sheets"][0]
    assert len(sheet["plc_io"]) == 2
    # Both the header KPI pill and tab badge derive from len(plc_io)
    assert "plc_io: (sh.plc_io || []).length" in html
    assert "plcio: (sh.plc_io || []).length" in html
    assert "plc_inputs_mapped || 0" not in html
