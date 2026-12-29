"""Multi-sheet .zip dossier tests: ordering, net prefixing, HTML, exports, CLI."""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile

from helpers import latching_project, plc_pneumatic_project, series_rung

from open_cimu.analysis import analyze_dossier, analyze_streams
from open_cimu.cli import main
from open_cimu.detector import CadStream, find_cad_streams
from open_cimu.export import (
    export_bundle_json,
    export_csv,
    export_plc_io_csv,
    export_st,
)
from open_cimu.model import ProjectDossier
from open_cimu.netlist import prefix_net_names
from open_cimu.parser_cad import parse_stream
from open_cimu.render_html import CSP_META, render_dossier_html


def _stream(name: str, text: str) -> CadStream:
    return CadStream(name=name, data=text.encode("cp1252"), origin=(name,))


def _two_streams() -> list[CadStream]:
    return [
        _stream("alpha.cad", series_rung()),
        _stream("beta.cad", latching_project()),
    ]


def _zip_with_streams(tmp_path, members: dict[str, bytes]):
    path = tmp_path / "bundle.zip"
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    return path


def _two_stream_zip(tmp_path):
    """Mixed .cad + extensionless members, deliberately inserted out of order."""
    return _zip_with_streams(
        tmp_path,
        {
            "zeta_project": latching_project().encode("cp1252"),  # extensionless
            "alpha.cad": series_rung().encode("cp1252"),
            "notes.txt": b"not a schematic",
        },
    )


def _single() -> ProjectDossier:
    return analyze_dossier(parse_stream("latch.cad", latching_project()))


def test_multisheet_zip_deterministic_member_order(tmp_path) -> None:
    path = _two_stream_zip(tmp_path)
    streams = find_cad_streams(path)
    # normalized member path ordering: alpha.cad before zeta_project
    assert [s.name for s in streams] == ["alpha.cad", "zeta_project"]
    dossiers = analyze_streams(streams)
    assert len(dossiers) == 2
    assert dossiers[0].source == "alpha.cad"
    assert dossiers[1].source == "zeta_project"
    # both parsed + analyzed independently
    assert dossiers[0].equations[0].st == "Q1 := I1 AND I2;"
    assert dossiers[1].equations[0].st == "Q1 := S1 AND K1;"


def test_cross_sheet_net_prefixing() -> None:
    dossiers = analyze_streams(
        [_stream("alpha.cad", series_rung()), _stream("beta.cad", series_rung())]
    )
    for sidx, dossier in enumerate(dossiers, start=1):
        for net in dossier.nets:
            if net.name:
                assert net.name.startswith(f"S{sidx}:")
    rail_names = [n.name for d in dossiers for n in d.nets if n.rail]
    assert "S1:+24V" in rail_names and "S2:+24V" in rail_names
    assert "S1:0V" in rail_names and "S2:0V" in rail_names  # no collisions


def test_single_sheet_names_unprefixed_backward_compat() -> None:
    dossier = _single()
    names = [n.name for n in dossier.nets if n.name]
    assert all(not name.startswith(("S1:", "S2:")) for name in names)
    assert "+24V" in names


def test_prefix_helper_noop_for_single_sheet() -> None:
    dossier = parse_stream("latch.cad", latching_project())
    before = [n.name for n in dossier.nets]
    prefix_net_names([dossier])
    assert [n.name for n in dossier.nets] == before


def test_multisheet_html_sheet_selector_present() -> None:
    dossiers = analyze_streams(_two_streams())
    html = render_dossier_html(dossiers, "bundle.zip")
    assert 'id="sheet-select"' in html
    assert "Hoja " in html  # localized ES option prefix
    assert html.count('<div class="sheet-body"><svg') == 2  # every sheet SVG embedded
    assert html.count('data-sheet-index="0"') == 1
    assert html.count('data-sheet-index="1"') == 1
    assert 'style="display:none"' in html  # inactive sheet hidden initially
    assert CSP_META in html


def test_single_sheet_html_hides_selector() -> None:
    dossier = _single()
    html = render_dossier_html([dossier], "latch.cad")
    # selector element exists in markup but is hidden for single-sheet projects
    assert 'id="sheet-select"' in html
    assert "sheetSelect.hidden = !multiSheet" in html
    assert html.count('<div class="sheet-body"><svg') == 1
    assert "multiSheet = payload.sheets.length > 1" in html


def test_multisheet_html_xss_safe_and_payload() -> None:
    dossiers = analyze_streams(_two_streams())
    html = render_dossier_html(dossiers, "bundle.zip")
    match = re.search(
        r'<script type="application/json" id="cimu-data">(.*?)</script>', html, re.DOTALL
    )
    assert match
    payload = json.loads(match.group(1))
    assert len(payload["sheets"]) == 2
    assert "<" not in match.group(1)  # no raw markup in the JSON data block
    for sh in payload["sheets"]:
        for net in sh["nets"]:
            if net["name"]:
                assert net["name"].startswith(("S1:", "S2:"))


def test_multisheet_bom_csv_sheet_column() -> None:
    dossiers = analyze_streams(_two_streams())
    rows = list(csv.reader(io.StringIO(export_csv(dossiers))))
    assert rows[0][0] == "sheet"
    assert rows[0][1:] == [
        "rec_id", "type_code", "label", "family", "description",
        "x", "y", "net1", "net2",
    ]
    assert {row[0] for row in rows[1:]} == {"alpha.cad", "beta.cad"}
    for row in rows[1:]:
        assert all(not cell.startswith("=") for cell in row)


def test_single_sheet_bom_csv_schema_unchanged() -> None:
    dossier = _single()
    rows = list(csv.reader(io.StringIO(export_csv(dossier))))
    assert rows[0][0] == "rec_id"  # no sheet column for single-sheet
    assert len(rows[0]) == 9


def test_multisheet_plc_io_csv_sheet_column_and_neutralization() -> None:
    dossiers = analyze_streams(
        [
            _stream("one.cad", plc_pneumatic_project()),
            _stream("two.cad", plc_pneumatic_project()),
        ]
    )
    rows = list(csv.reader(io.StringIO(export_plc_io_csv(dossiers))))
    assert rows[0][0] == "sheet"
    assert {row[0] for row in rows[1:]} == {"one.cad", "two.cad"}
    # field-device labels starting with '-' are formula-neutralized
    devices = [row[4] for row in rows[1:]]
    assert any(dev.startswith("'-a") for dev in devices)


def test_multisheet_st_section_headers() -> None:
    dossiers = analyze_streams(
        [_stream("one.cad", series_rung()), _stream("two.cad", series_rung())]
    )
    text = export_st(dossiers)
    assert "(* Sheet 1: one.cad *)" in text
    assert "(* Sheet 2: two.cad *)" in text
    assert text.count("Q1 := I1 AND I2;") == 2


def test_single_sheet_st_output_unchanged() -> None:
    dossier = _single()
    text = export_st(dossier)
    assert "(* Sheet " not in text
    assert "(* open-cimu rung equations - latch.cad *)" in text


def test_export_bundle_json_multi_vs_single() -> None:
    dossiers = [_single(), _single()]
    data = json.loads(export_bundle_json(dossiers, "bundle.zip"))
    assert len(data["sheets"]) == 2
    single = json.loads(export_bundle_json([dossiers[0]]))
    assert "summary" in single  # single dossier object, not a bundle


def test_cli_report_multisheet_zip(tmp_path, capsys) -> None:
    zip_path = _two_stream_zip(tmp_path)
    out_html = tmp_path / "dossier.html"
    out_json = tmp_path / "project.json"
    out_csv = tmp_path / "bom.csv"
    assert (
        main(
            [
                "report", str(zip_path), "-o", str(out_html),
                "--json-out", str(out_json), "--csv-out", str(out_csv),
            ]
        )
        == 0
    )
    assert capsys.readouterr().out.count("wrote") == 3
    html = out_html.read_text(encoding="utf-8")
    assert 'id="sheet-select"' in html
    assert html.count('<div class="sheet-body"><svg') == 2
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert len(data["sheets"]) == 2
    rows = list(csv.reader(io.StringIO(out_csv.read_text(encoding="utf-8"))))
    assert rows[0][0] == "sheet"


def test_cli_inspect_multisheet_zip_human_and_json(tmp_path, capsys) -> None:
    zip_path = _two_stream_zip(tmp_path)
    assert main(["inspect", str(zip_path)]) == 0
    out = capsys.readouterr().out
    assert "--- sheet 1/2: alpha.cad ---" in out
    assert "--- sheet 2/2: zeta_project ---" in out
    assert "Q1 := I1 AND I2;" in out
    assert "Q1 := S1 AND K1;" in out
    assert main(["inspect", str(zip_path), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert isinstance(payload, list) and len(payload) == 2
    assert payload[0]["summary"]["coils_solved"] == 1
    assert payload[1]["summary"]["coils_solved"] == 1


def test_sheet_selector_visibility_matches_sheet_count() -> None:
    for count in (1, 2, 3):
        dossiers = [_single() for _ in range(count)]
        html = render_dossier_html(dossiers, "bundle.zip")
        assert html.count('<div class="sheet-body"><svg') == count
        # selector always in markup; visibility is driven by sheet count
        assert "sheetSelect.hidden = !multiSheet" in html
        if count > 1:
            assert html.count("data-sheet-index=") == count
