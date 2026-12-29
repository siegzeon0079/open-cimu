"""HTML dossier tests: CSP, tabs, EN/ES, payload, CSV formula neutralization."""

from __future__ import annotations

import csv
import io
import json
import re

from helpers import build_stream, component, latching_project, wire

from open_cimu.parser_cad import parse_stream
from open_cimu.render_html import (
    CSP_META,
    csv_safe_cell,
    export_csv,
    export_json,
    render_dossier_html,
)

TAB_IDS = ["schematics", "components", "netlist", "plcio", "lint", "export"]


def test_csv_safe_cell_neutralizes_formulas() -> None:
    assert csv_safe_cell("=CMD('calc')") == "'=CMD('calc')"
    assert csv_safe_cell("+1") == "'+1"
    assert csv_safe_cell("-2") == "'-2"
    assert csv_safe_cell("@SUM(A1:A2)") == "'@SUM(A1:A2)"
    assert csv_safe_cell("\tTAB") == "'\tTAB"
    assert csv_safe_cell("\rCR") == "'\rCR"
    assert csv_safe_cell("plain label") == "plain label"
    assert csv_safe_cell("") == ""
    assert csv_safe_cell(None) == ""
    assert csv_safe_cell(42) == "42"


def test_export_csv_neutralizes_every_cell() -> None:
    dossier = parse_stream(
        "evil.cad", build_stream([component(1, "10050", label="=HYPERLINK('x')")])
    )
    text = export_csv(dossier)
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0][0] == "rec_id"
    assert rows[1][2] == "'=HYPERLINK('x')"


def test_export_json_round_trips() -> None:
    dossier = parse_stream("latch.cad", latching_project())
    data = json.loads(export_json(dossier))
    assert data["summary"]["components"] == 5


def test_dossier_has_csp_and_tabs() -> None:
    dossier = parse_stream("latch.cad", latching_project())
    html = render_dossier_html([dossier], "latch.cad")
    assert CSP_META in html
    for tab in TAB_IDS:
        assert f'data-tab="{tab}"' in html
    assert "default-src 'none'" in html


def test_dossier_payload_is_parseable_json() -> None:
    dossier = parse_stream("latch.cad", latching_project())
    html = render_dossier_html([dossier], "latch.cad")
    match = re.search(
        r'<script type="application/json" id="cimu-data">(.*?)</script>', html, re.DOTALL
    )
    assert match
    payload = json.loads(match.group(1))
    assert payload["version"] == "0.1.0"
    sheet = payload["sheets"][0]
    assert sheet["summary"]["components"] == 5
    assert len(sheet["nets"]) >= 3
    # raw "<" never appears inside the JSON data block (script breakout defense)
    assert "<" not in match.group(1)


def test_dossier_inline_svg_and_theme_tokens() -> None:
    dossier = parse_stream("latch.cad", latching_project())
    html = render_dossier_html([dossier], "latch.cad")
    assert "<svg" in html  # inline schematic
    assert "[data-theme=\"dark\"]" in html or "[data-theme='dark']" in html
    assert "--svg-wire" in html


def test_dossier_en_es_toggle_strings() -> None:
    dossier = parse_stream("latch.cad", latching_project())
    html = render_dossier_html([dossier], "latch.cad")
    assert 'id="lang-en"' in html and 'id="lang-es"' in html
    assert "Toggle Theme" in html
    assert "Cambiar tema" in html


def test_dossier_escapes_html_in_titles() -> None:
    records = [component(1, "10050", label="K1")]
    stream = build_stream(records, title="RIG <A> & B")
    dossier = parse_stream("esc.cad", stream)
    html = render_dossier_html([dossier], "esc.cad")
    assert "RIG &lt;A&gt; &amp; B" in html
    assert "RIG <A>" not in html


def test_dossier_multiple_sheets() -> None:
    d1 = parse_stream("one.cad", build_stream([component(1, "10050", label="K1")]))
    d2 = parse_stream("two.cad", build_stream([wire(2, x=0, y=0, x2=9, y2=9, net=1)]))
    html = render_dossier_html([d1, d2], "bundle.zip")
    assert html.count("<svg") == 2
    assert "one.cad" in html and "two.cad" in html
