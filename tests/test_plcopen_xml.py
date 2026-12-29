"""PLCopen TC6 0201 XML export tests (C3.2)."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET

from helpers import latching_project, plc_pneumatic_project

from open_cimu.analysis import analyze_dossier
from open_cimu.cli import main
from open_cimu.export import export_plcopen_xml
from open_cimu.model import PlcIoChannel, ProjectDossier, RungEquation
from open_cimu.parser_cad import parse_stream
from open_cimu.plcopen_xml import TC6_NS, XHTML_NS
from open_cimu.render_html import render_dossier_html

NS = {"tc6": TC6_NS, "xhtml": XHTML_NS}


def _analyzed(stream: str, name: str = "fixture.cad") -> ProjectDossier:
    return analyze_dossier(parse_stream(name, stream))


def test_single_sheet_tc6_structure_and_st_body() -> None:
    dossier = _analyzed(latching_project(), "latch.cad")
    xml_text = export_plcopen_xml(dossier, project_name="LatchProject")
    root = ET.fromstring(xml_text)

    assert root.tag == f"{{{TC6_NS}}}project"
    header = root.find("tc6:fileHeader", NS)
    assert header is not None
    assert header.attrib["companyName"] == "open-cimu"
    assert header.attrib["productName"] == "open-cimu"
    assert header.attrib["productVersion"]
    assert header.attrib["creationDateTime"]

    content = root.find("tc6:contentHeader", NS)
    assert content is not None and content.attrib["name"] == "LatchProject"
    for lang in ("fbd", "ld", "sfc"):
        assert content.find(f"tc6:coordinateInfo/tc6:{lang}/tc6:scaling", NS) is not None

    pous = root.findall("tc6:types/tc6:pous/tc6:pou", NS)
    assert len(pous) == 1
    pou = pous[0]
    assert pou.attrib["name"] == "Main"
    assert pou.attrib["pouType"] == "program"

    vars_el = pou.findall("tc6:interface/tc6:localVars/tc6:variable", NS)
    var_names = {v.attrib["name"] for v in vars_el}
    assert {"S1", "K1", "Q1"}.issubset(var_names)
    for var_el in vars_el:
        assert var_el.find("tc6:type/tc6:BOOL", NS) is not None

    st_node = pou.find("tc6:body/tc6:ST/xhtml:p", NS)
    assert st_node is not None and st_node.text is not None
    assert "(* Rung 1: Q1 *)" in st_node.text
    assert "Q1 := S1 AND K1;" in st_node.text

    inst = root.find(
        "tc6:instances/tc6:configurations/tc6:configuration/tc6:resource/tc6:task/tc6:pouInstance",
        NS,
    )
    assert inst is not None and inst.attrib["name"] == "Main"


def test_ton_instance_and_plc_io_address_declarations() -> None:
    dossier = ProjectDossier(
        source="timer_sheet.cad",
        equations=[
            RungEquation(
                coil_label="Q1",
                coil_kind="=",
                coil_type_code="10060",
                expression="TON(T1, IN=I1, PT=T#5s)",
                st="Q1 := TON(T1, IN=I1, PT=T#5s);",
                solved=True,
            ),
            RungEquation(
                coil_label="Q2",
                coil_kind="=",
                coil_type_code="10060",
                expression="",
                st="",
                solved=False,
            ),
        ],
        plc_io=[
            PlcIoChannel(
                plc_label="PLC1",
                plc_type="LOGO!",
                terminal="I1",
                direction="input",
                field_device="S1",
                mapped=True,
            ),
            PlcIoChannel(
                plc_label="PLC1",
                plc_type="LOGO!",
                terminal="Q1",
                direction="output",
                field_device="K1",
                mapped=True,
            ),
        ],
    )
    root = ET.fromstring(export_plcopen_xml(dossier))
    pou = root.find("tc6:types/tc6:pous/tc6:pou", NS)
    assert pou is not None

    by_name = {
        v.attrib["name"]: v for v in pou.findall("tc6:interface/tc6:localVars/tc6:variable", NS)
    }
    assert by_name["T1"].find("tc6:type/tc6:derived", NS).attrib["name"] == "TON"
    assert by_name["I1"].find("tc6:type/tc6:BOOL", NS) is not None
    assert by_name["I1"].attrib["address"] == "%IX0.1"
    assert by_name["Q1"].attrib["address"] == "%QX0.1"

    doc = pou.find("tc6:documentation/xhtml:p", NS)
    assert doc is not None and doc.text is not None
    assert "Unsolved rung 2: Q2" in doc.text


def test_multisheet_pou_names_and_xml_escaping() -> None:
    d1 = _analyzed(latching_project(), "Panel <A> & 1.cad")
    d2 = _analyzed(plc_pneumatic_project(), "Panel <A> & 1.cad")
    xml_text = export_plcopen_xml([d1, d2], project_name='Rig "X" <1> & Y')
    root = ET.fromstring(xml_text)

    content = root.find("tc6:contentHeader", NS)
    assert content is not None and content.attrib["name"] == 'Rig "X" <1> & Y'

    pous = root.findall("tc6:types/tc6:pous/tc6:pou", NS)
    assert len(pous) == 2
    names = [p.attrib["name"] for p in pous]
    assert len(set(names)) == 2
    for name in names:
        assert name.isascii() and "<" not in name and "&" not in name

    st0 = pous[0].find("tc6:body/tc6:ST/xhtml:p", NS)
    assert st0 is not None and st0.text is not None
    assert "(* Sheet 1: Panel <A> & 1.cad *)" in st0.text


def test_cli_plcopen_out_and_html_button(tmp_path, capsys) -> None:
    cad = tmp_path / "sample.cad"
    cad.write_text(latching_project(), encoding="cp1252")
    out_html = tmp_path / "dossier.html"
    out_xml = tmp_path / "plcopen.xml"

    assert (
        main(
            [
                "report",
                str(cad),
                "-o",
                str(out_html),
                "--plcopen-out",
                str(out_xml),
            ]
        )
        == 0
    )
    assert "wrote" in capsys.readouterr().out
    root = ET.fromstring(out_xml.read_text(encoding="utf-8"))
    assert root.tag == f"{{{TC6_NS}}}project"

    html = render_dossier_html([_analyzed(latching_project(), "sample.cad")], "sample.cad")
    assert "Download plcopen.xml" in html
    assert "Descargar plcopen.xml" in html
    match = re.search(
        r'<script type="application/json" id="cimu-plcopen">(.*?)</script>', html, re.DOTALL
    )
    assert match
    assert "<" not in match.group(1)
    embedded_xml = json.loads(match.group(1))["xml"]
    assert ET.fromstring(embedded_xml).tag == f"{{{TC6_NS}}}project"
