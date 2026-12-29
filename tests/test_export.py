"""Export layer tests: CSV formula neutralization, JSON/CSV/ST serialization."""

from __future__ import annotations

import csv
import io
import json

from helpers import build_stream, component, latching_project, plc_pneumatic_project

from open_cimu.analysis import analyze_dossier
from open_cimu.export import (
    BOM_CSV_HEADER,
    PLC_IO_CSV_HEADER,
    XREF_CSV_HEADER,
    csv_safe_cell,
    export_csv,
    export_json,
    export_plc_io_csv,
    export_st,
    export_xref_csv,
)
from open_cimu.parser_cad import parse_stream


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
    assert tuple(rows[0]) == BOM_CSV_HEADER
    assert rows[1][2] == "'=HYPERLINK('x')"


def test_export_json_round_trips_full_dossier() -> None:
    dossier = analyze_dossier(parse_stream("latch.cad", latching_project()))
    data = json.loads(export_json(dossier))
    assert data["summary"]["components"] == 5
    assert data["summary"]["coils_solved"] == 1
    assert len(data["equations"]) == 1
    assert data["equations"][0]["st"] == "Q1 := S1 AND K1;"
    assert data["lint_findings"] == []
    assert "wire_idxs" in data["nets"][0]


def test_export_st_listing() -> None:
    dossier = analyze_dossier(parse_stream("latch.cad", latching_project()))
    text = export_st(dossier)
    assert "Q1 := S1 AND K1;" in text
    assert text.startswith("(* open-cimu rung equations")


def test_export_st_marks_unsolved_rungs() -> None:
    from helpers import cycle_rung

    dossier = analyze_dossier(parse_stream("cycle.cad", cycle_rung()))
    text = export_st(dossier)
    assert "could not be solved" in text


def test_export_plc_io_csv() -> None:
    dossier = analyze_dossier(parse_stream("pp.cad", plc_pneumatic_project()))
    text = export_plc_io_csv(dossier)
    rows = list(csv.reader(io.StringIO(text)))
    assert tuple(rows[0]) == PLC_IO_CSV_HEADER
    body = {row[1]: row for row in rows[1:]}
    assert set(body) == {"I1", "I2", "I3", "Q1", "Q2"}
    assert body["I1"][3] == "S1"
    assert body["Q1"][3] == "ev1"
    assert body["Q1"][8] == "yes"


def test_plc_io_csv_neutralizes_labels() -> None:
    stream = build_stream(
        [
            component(1, "9003", label="-ev1", extra="##A1#A2######", x=48, y=180, bx=-15, by=-3, w=9, h=15),
        ]
    )
    dossier = analyze_dossier(parse_stream("dash.cad", stream))
    text = export_csv(dossier)
    assert "'-ev1" in text


def test_export_xref_csv_single_sheet_schema() -> None:
    dossier = analyze_dossier(parse_stream("latch.cad", latching_project()))
    text = export_xref_csv(dossier)
    rows = list(csv.reader(io.StringIO(text)))
    assert tuple(rows[0]) == XREF_CSV_HEADER
    assert rows[0][0] == "label"  # no sheet column for single-sheet projects
    # labels starting with '-' (like the -X rails) are formula-neutralized
    labels = {row[0].lstrip("'") for row in rows[1:]}
    assert labels == {"-X", "S1", "K1", "Q1"}
    by_label = {row[0].lstrip("'"): row for row in rows[1:]}
    assert by_label["-X"][0] == "'-X"  # the apostrophe prefix is preserved
    # list columns are joined with "; " (K1 net names + connected labels)
    assert by_label["K1"][2] == "ladder"
    assert "S1" in by_label["K1"][5] and "Q1" in by_label["K1"][5]


def test_export_xref_csv_multi_sheet_sheet_column() -> None:
    d1 = analyze_dossier(parse_stream("one.cad", latching_project()))
    d2 = analyze_dossier(parse_stream("two.cad", latching_project()))
    text = export_xref_csv([d1, d2])
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0][0] == "sheet"
    assert rows[0][1:] == list(XREF_CSV_HEADER)
    assert {row[0] for row in rows[1:]} == {"one.cad", "two.cad"}


def test_export_xref_csv_neutralizes_formula_labels() -> None:
    stream = build_stream(
        [
            component(1, "9003", label="=SUM(A1:A2)", extra="##A1#A2######", x=48, y=180, bx=-15, by=-3, w=9, h=15),
        ]
    )
    dossier = analyze_dossier(parse_stream("evil.cad", stream))
    text = export_xref_csv(dossier)
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[1][0] == "'=SUM(A1:A2)"
