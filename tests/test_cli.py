"""CLI tests: --version, inspect, report (HTML + JSON + CSV outputs)."""

from __future__ import annotations

import csv
import io
import json

import pytest
from helpers import build_stream, component, latching_project, wire

from open_cimu.cli import main


@pytest.fixture()
def cad_file(tmp_path):
    p = tmp_path / "synthetic_project.cad"
    p.write_text(latching_project(), encoding="cp1252")
    return p


@pytest.fixture()
def extensionless_file(tmp_path):
    p = tmp_path / "extensionless_project"
    p.write_text(
        build_stream([component(1, "10050", label="K1"), wire(2, x=0, y=0, x2=9, y2=9, net=1)]),
        encoding="cp1252",
    )
    return p


def test_version_prints_and_exits_zero(capsys) -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["--version"])
    assert excinfo.value.code == 0
    assert capsys.readouterr().out.strip() == "open-cimu 0.9.11"


def test_inspect_human_summary(cad_file, capsys) -> None:
    assert main(["inspect", str(cad_file)]) == 0
    out = capsys.readouterr().out
    assert "source:" in out
    assert "components: 5" in out
    assert "nets:" in out
    assert "sheet: 400 x 400" in out
    assert "coils solved: 1/1" in out
    assert "xref labels: 4" in out
    assert "bom groups:" in out
    assert "rung equations (Boolean / ST):" in out
    assert "Q1 := S1 AND K1;" in out


def test_inspect_json(cad_file, capsys) -> None:
    assert main(["inspect", str(cad_file), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["summary"]["components"] == 5
    assert payload["sheet"]["width"] == 400.0
    assert len(payload["nets"]) >= 3
    assert any(c["type_code"] == "8000" for c in payload["components"])
    # C1.3 surfaces: equations, plc_io, and lint in inspect --json
    assert payload["summary"]["coils_solved"] == 1
    assert payload["equations"][0]["st"] == "Q1 := S1 AND K1;"
    assert payload["plc_io"] == []
    assert payload["lint_findings"] == []


def test_inspect_extensionless(extensionless_file, capsys) -> None:
    assert main(["inspect", str(extensionless_file)]) == 0
    assert "components: 1" in capsys.readouterr().out


def test_inspect_missing_file(capsys) -> None:
    assert main(["inspect", "does_not_exist.cad"]) == 1
    assert "open-cimu:" in capsys.readouterr().err


def test_inspect_bad_magic(tmp_path, capsys) -> None:
    p = tmp_path / "junk.cad"
    p.write_bytes(b"garbage bytes")
    assert main(["inspect", str(p)]) == 1
    assert "bad magic" in capsys.readouterr().err


def test_report_writes_html_json_csv(cad_file, tmp_path, capsys) -> None:
    out_html = tmp_path / "dossier.html"
    out_json = tmp_path / "project.json"
    out_csv = tmp_path / "bom.csv"
    out_xref = tmp_path / "xref.csv"
    assert (
        main(
            [
                "report",
                str(cad_file),
                "-o",
                str(out_html),
                "--json-out",
                str(out_json),
                "--csv-out",
                str(out_csv),
                "--xref-csv",
                str(out_xref),
            ]
        )
        == 0
    )
    assert capsys.readouterr().out.count("wrote") == 4
    html = out_html.read_text(encoding="utf-8")
    assert "Content-Security-Policy" in html
    assert "<svg" in html
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["summary"]["wires"] == 5
    rows = list(csv.reader(io.StringIO(out_csv.read_text(encoding="utf-8"))))
    assert rows[0][:3] == ["rec_id", "type_code", "label"]
    assert len(rows) == 6  # header + 5 components
    xref_rows = list(csv.reader(io.StringIO(out_xref.read_text(encoding="utf-8"))))
    assert xref_rows[0][0] == "label"
    assert {row[0].lstrip("'") for row in xref_rows[1:]} == {"-X", "S1", "K1", "Q1"}


def test_report_extensionless(extensionless_file, tmp_path) -> None:
    out_html = tmp_path / "dossier.html"
    assert main(["report", str(extensionless_file), "-o", str(out_html)]) == 0
    assert out_html.stat().st_size > 1000
