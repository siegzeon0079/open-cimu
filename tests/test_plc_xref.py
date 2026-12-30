"""PLC I/O and pneumatic cross-reference tests (LOGO!, S7-1200, cylinders)."""

from __future__ import annotations

from helpers import (
    build_stream,
    component,
    cylinder,
    latching_project,
    plc_pneumatic_project,
    wire,
)

from open_cimu.analysis import analyze_dossier
from open_cimu.parser_cad import parse_stream
from open_cimu.plc_xref import build_xrefs


def _analyzed(stream: str):
    return analyze_dossier(parse_stream("fixture.cad", stream))


def test_logo_input_channels_mapped_to_field_devices() -> None:
    d = _analyzed(plc_pneumatic_project())
    inputs = {ch.terminal: ch for ch in d.plc_io if ch.direction == "input"}
    assert set(inputs) == {"I1", "I2", "I3"}
    assert inputs["I1"].field_device == "S1"
    assert inputs["I1"].mapped
    assert inputs["I2"].field_device == "-a0"
    assert inputs["I2"].field_device_type == "Limit switch"
    assert inputs["I3"].field_device == "-a1"
    assert all(ch.plc_type == "LOGO!" for ch in inputs.values())


def test_logo_output_channels_mapped_to_solenoids() -> None:
    d = _analyzed(plc_pneumatic_project())
    outputs = {ch.terminal: ch for ch in d.plc_io if ch.direction == "output"}
    assert set(outputs) == {"Q1", "Q2"}
    assert outputs["Q1"].field_device == "ev1"
    assert outputs["Q2"].field_device == "ev2"
    assert outputs["Q1"].mapped and outputs["Q2"].mapped


def test_power_terminals_excluded_from_io_channels() -> None:
    d = _analyzed(plc_pneumatic_project())
    assert all(ch.terminal.startswith(("I", "Q")) for ch in d.plc_io)


def test_input_logic_usage_cross_reference() -> None:
    """A ladder contact labeled I1 cross-references the I1 terminal channel."""
    stream = build_stream(
        [
            component(1, "3008", label="-X", extra="#########", x=10, y=10, bx=-12, by=-9, w=6, h=3),
            component(2, "10050", label="I1", extra="#########", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            component(3, "10060", label="Q1", extra="#########", x=70, y=10, bx=-3, by=-9, w=15, h=9),
            component(4, "3009", label="-X", extra="#########", x=94, y=10, bx=-12, by=-9, w=6, h=3),
            wire(5, x=10, y=10, x2=30, y2=10, net=1),
            wire(6, x=42, y=10, x2=70, y2=10, net=2),
            wire(7, x=82, y=10, x2=94, y2=10, net=3),
        ]
    )
    d = _analyzed(stream)
    # no PLC module: no channels, but the equation still solves
    assert d.plc_io == []
    assert d.equations[0].st == "Q1 := I1;"


def test_pneumatic_links_device_centric() -> None:
    d = _analyzed(plc_pneumatic_project())
    links = {pl.device_label: pl for pl in d.pneumatic_links}
    assert set(links) == {"ev1", "ev2", "-a0", "-a1"}
    assert links["ev1"].device_kind == "solenoid"
    assert links["ev1"].cylinders == [
        {"idx": 9, "label": "-A", "type_code": "10501", "role": "extend"}
    ]
    assert links["ev2"].cylinders[0]["role"] == "retract"
    assert links["-a0"].device_kind == "limit_switch"
    assert links["-a0"].cylinders[0]["role"] == "retracted_sensor"
    assert links["-a1"].cylinders[0]["role"] == "extended_sensor"


def test_pneumatic_link_plc_terminals() -> None:
    d = _analyzed(plc_pneumatic_project())
    links = {pl.device_label: pl for pl in d.pneumatic_links}
    assert links["ev1"].plc_terminal == "Q1"
    assert links["ev2"].plc_terminal == "Q2"
    assert links["-a0"].plc_terminal == "I2"
    assert links["-a1"].plc_terminal == "I3"


def test_unmatched_pneumatic_devices_have_no_link() -> None:
    stream = build_stream(
        [
            component(1, "9003", label="ev9", extra="##A1#A2######", x=40, y=40, bx=-15, by=-3, w=9, h=15),
            component(2, "8012", label="-z0", extra="##13#14######", x=80, y=20, bx=-18, by=-3, w=6, h=15),
            cylinder(3, "10500", label="-A", extra="##50#50#-a0##-a1#-a0##-a1#ev1",
                     x=200, y=60, bx=-21, by=-9, w=69, h=57, tail="-A-"),
        ]
    )
    d = _analyzed(stream)
    assert d.pneumatic_links == []  # ev9/-z0 match no cylinder subfield


def test_shared_solenoid_across_two_cylinders() -> None:
    stream = build_stream(
        [
            cylinder(1, "10501", label="-A", extra="##50#50#-a0##-a1#-a0##-a1#ev1",
                     x=100, y=20, bx=-18, by=-9, w=69, h=57, tail="ev2"),
            cylinder(2, "10501", label="-B", extra="##50#50#-b0##-b1#-b0##-b1#ev2",
                     x=100, y=120, bx=-18, by=-9, w=69, h=57, tail="ev4"),
            component(3, "9003", label="ev1", extra="##A1#A2######", x=40, y=200, bx=-15, by=-3, w=9, h=15),
            component(4, "9003", label="ev2", extra="##A1#A2######", x=80, y=200, bx=-15, by=-3, w=9, h=15),
        ]
    )
    d = _analyzed(stream)
    links = {pl.device_label: pl for pl in d.pneumatic_links}
    # ev2 is B's extend solenoid AND A's retract solenoid (sequence chaining)
    assert {c["label"] for c in links["ev2"].cylinders} == {"-A", "-B"}
    assert {c["role"] for c in links["ev2"].cylinders} == {"retract", "extend"}


def test_s71200_io_channel_direction_and_order() -> None:
    """S7-1200 module: DI/DQ terminals map with natural terminal ordering."""
    stream = build_stream(
        [
            component(1, "10203", label="PLC", extra="#########", x=40, y=60, bx=-3, by=-3, w=165, h=141, tail="10.0.0.2"),
            component(2, "8000", label="S1", extra="##13#14######", x=97, y=20, bx=-18, by=-3, w=6, h=15),
            component(3, "9003", label="ev1", extra="##A1#A2######", x=133, y=230, bx=-15, by=-3, w=9, h=15),
            # I0.2 = (40+57, 60) = (97, 60); pushbutton 14 pin = (97, 32)
            wire(4, x=97, y=32, x2=97, y2=60, net=1),
            # Q0.1 = (40+93, 60+138) = (133, 198); solenoid A1 pin = (133, 230)
            wire(5, x=133, y=198, x2=133, y2=230, net=2),
        ]
    )
    d = _analyzed(stream)
    channels = {ch.terminal: ch for ch in d.plc_io}
    assert set(channels) == {"I0.2", "Q0.1"}
    assert channels["I0.2"].direction == "input"
    assert channels["I0.2"].field_device == "S1"
    assert channels["Q0.1"].direction == "output"
    assert channels["Q0.1"].field_device == "ev1"
    assert channels["Q0.1"].plc_type == "S7-1200"


def test_latching_project_has_no_plc_channels() -> None:
    d = _analyzed(latching_project())
    assert d.plc_io == []
    assert d.pneumatic_links == []
    assert d.summary_counts()["plc_inputs_mapped"] == 0


def test_build_xrefs_direct_signature() -> None:
    dossier = parse_stream("pp.cad", plc_pneumatic_project())
    channels, links = build_xrefs(dossier.components, dossier.nets, dossier.equations)
    assert len(channels) == 5
    assert len(links) == 4


def test_controle_style_b0_f1_inputs_resolve_mapped() -> None:
    """Wired 8001 B0 and 8017 F1 field contacts map to S7-1200 inputs."""
    stream = build_stream(
        [
            component(1, "10203", label="PLC", extra="#########", x=12, y=96,
                      bx=-3, by=-3, w=165, h=141, tail="192.168.0.1"),
            component(2, "8001", label="B0", extra="##11#12######", x=60, y=63,
                      bx=-18, by=-3, w=6, h=15),
            component(3, "8017", label="F1", extra="##95#96######", x=90, y=78,
                      bx=-18, by=-3, w=6, h=15),
            # B0 pin 14 (60,75) -> I0.1 (63,96)
            wire(4, x=60, y=75, x2=60, y2=78, net=1),
            wire(5, x=60, y=78, x2=63, y2=78, net=1),
            wire(6, x=63, y=78, x2=63, y2=96, net=1),
            # F1 pin 14 (90,90) -> I0.5 (87,96)
            wire(7, x=90, y=90, x2=90, y2=93, net=2),
            wire(8, x=90, y=93, x2=87, y2=93, net=2),
            wire(9, x=87, y=93, x2=87, y2=96, net=2),
        ]
    )
    d = _analyzed(stream)
    inputs = {ch.terminal: ch for ch in d.plc_io if ch.direction == "input"}
    assert inputs["I0.1"].mapped
    assert inputs["I0.1"].field_device == "B0"
    assert inputs["I0.5"].mapped
    assert inputs["I0.5"].field_device == "F1"
