"""Declarative lint engine tests: all 7 rules plus false-positive guards."""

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
from open_cimu.lint import LINT_RULES, LintContext, run_lint
from open_cimu.parser_cad import parse_stream


def _analyzed(stream: str):
    return analyze_dossier(parse_stream("fixture.cad", stream))


def _codes(dossier) -> set[str]:
    return {f.code for f in dossier.lint_findings}


def test_seven_rules_registered_in_order() -> None:
    names = [fn.__name__ for fn in LINT_RULES]
    assert names == [
        "wired_input_unused_in_logic",
        "wired_output_undriven_in_logic",
        "logic_input_unwired_on_plc",
        "logic_output_unwired_on_plc",
        "duplicate_normal_coil",
        "case_mismatch_tags",
        "solenoid_shared_across_cylinders",
    ]


def test_wired_input_unused_in_logic() -> None:
    d = _analyzed(plc_pneumatic_project())  # no contacts at all
    findings = [f for f in d.lint_findings if f.code == "wired_input_unused_in_logic"]
    assert {f.detail.split("|")[0] for f in findings} == {"I1", "I2", "I3"}
    assert all(f.severity == "warning" for f in findings)


def test_wired_output_undriven_in_logic() -> None:
    d = _analyzed(plc_pneumatic_project())  # no coils / gates at all
    findings = [f for f in d.lint_findings if f.code == "wired_output_undriven_in_logic"]
    assert {f.detail.split("|")[0] for f in findings} == {"Q1", "Q2"}


def _plc_with_contact_and_coil() -> str:
    """LOGO with wired I1/Q1 plus a contact I1 and coil Q1 (both used and driven)."""
    return build_stream(
        [
            component(1, "3008", label="-X", extra="#########", x=20, y=20, bx=-12, by=-9, w=6, h=3),
            component(2, "8000", label="S1", extra="##13#14######", x=40, y=20, bx=-18, by=-3, w=6, h=15),
            component(3, "10202", label="LOGO", extra="#########", x=36, y=51, bx=-3, by=-3, w=87, h=105),
            component(4, "9003", label="ev1", extra="##A1#A2######", x=48, y=180, bx=-15, by=-3, w=9, h=15),
            component(5, "3009", label="-X", extra="#########", x=54, y=140, bx=-12, by=-9, w=6, h=3),
            # ladder rung: rail -> contact I1 -> coil Q1 -> 0V
            component(6, "10050", label="I1", extra="#########", x=30, y=250, bx=-3, by=-9, w=15, h=9),
            component(7, "10060", label="Q1", extra="#########", x=70, y=250, bx=-3, by=-9, w=15, h=9),
            component(8, "3008", label="-X", extra="#########", x=10, y=250, bx=-12, by=-9, w=6, h=3),
            component(9, "3009", label="-X", extra="#########", x=94, y=250, bx=-12, by=-9, w=6, h=3),
            # wiring: S1 -> I1 terminal (60, 51)
            wire(10, x=20, y=20, x2=40, y2=20, net=1),
            wire(11, x=40, y=32, x2=60, y2=32, net=2),
            wire(12, x=60, y=32, x2=60, y2=51, net=2),
            # Q1 pair -> ev1 / 0V
            wire(13, x=48, y=153, x2=48, y2=180, net=3),
            wire(14, x=54, y=153, x2=54, y2=140, net=4),
            # rung wires
            wire(15, x=10, y=250, x2=30, y2=250, net=5),
            wire(16, x=42, y=250, x2=70, y2=250, net=6),
            wire(17, x=82, y=250, x2=94, y2=250, net=7),
        ]
    )


def test_used_and_driven_channels_produce_no_io_lint() -> None:
    d = _analyzed(_plc_with_contact_and_coil())
    codes = _codes(d)
    assert "wired_input_unused_in_logic" not in codes  # I1 is used by the contact
    assert "wired_output_undriven_in_logic" not in codes  # Q1 is driven by the coil
    assert d.equations[0].st == "Q1 := I1;"


def test_logic_input_unwired_on_plc() -> None:
    stream = build_stream(
        [
            component(1, "10202", label="LOGO", extra="#########", x=36, y=51, bx=-3, by=-3, w=87, h=105),
            # contact references I4 (exists on the LOGO map) but I4 is unwired
            component(2, "10050", label="I4", extra="#########", x=30, y=250, bx=-3, by=-9, w=15, h=9),
            component(3, "10060", label="Q1", extra="#########", x=70, y=250, bx=-3, by=-9, w=15, h=9),
        ]
    )
    d = _analyzed(stream)
    findings = [f for f in d.lint_findings if f.code == "logic_input_unwired_on_plc"]
    assert len(findings) == 1
    assert findings[0].detail == "I4"
    assert findings[0].severity == "warning"


def test_logic_input_unwired_no_false_positives() -> None:
    """Relay-only sheets and non-terminal contact tags never fire the rule."""
    d = _analyzed(latching_project())  # no PLC module at all; contacts K1/S1
    assert "logic_input_unwired_on_plc" not in _codes(d)
    # PLC present, but the contact tag is a plain relay tag (no terminal match)
    stream = build_stream(
        [
            component(1, "10202", label="LOGO", extra="#########", x=36, y=51, bx=-3, by=-3, w=87, h=105),
            component(2, "10050", label="K1", extra="#########", x=30, y=250, bx=-3, by=-9, w=15, h=9),
            component(3, "10060", label="M1", extra="#########", x=70, y=250, bx=-3, by=-9, w=15, h=9),
        ]
    )
    d = _analyzed(stream)
    assert "logic_input_unwired_on_plc" not in _codes(d)
    assert "logic_output_unwired_on_plc" not in _codes(d)


def test_logic_output_unwired_on_plc() -> None:
    stream = build_stream(
        [
            component(1, "10202", label="LOGO", extra="#########", x=36, y=51, bx=-3, by=-3, w=87, h=105),
            # coil drives Q3 (exists on the LOGO map) but Q3 is unwired
            component(2, "10060", label="Q3", extra="#########", x=70, y=250, bx=-3, by=-9, w=15, h=9),
        ]
    )
    d = _analyzed(stream)
    findings = [f for f in d.lint_findings if f.code == "logic_output_unwired_on_plc"]
    assert len(findings) == 1
    assert findings[0].detail == "Q3"


def test_duplicate_normal_coil() -> None:
    stream = build_stream(
        [
            component(1, "10060", label="M1", extra="#########", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            component(2, "10060", label="M1", extra="#########", x=30, y=60, bx=-3, by=-9, w=15, h=9),
            # S/R coil pairs sharing a tag are legal and must NOT fire
            component(3, "10061", label="Q1", extra="#########", x=30, y=110, bx=-3, by=-9, w=15, h=9),
            component(4, "10062", label="Q1", extra="#########", x=30, y=160, bx=-3, by=-9, w=15, h=9),
        ]
    )
    d = _analyzed(stream)
    findings = [f for f in d.lint_findings if f.code == "duplicate_normal_coil"]
    assert len(findings) == 1
    assert findings[0].detail == "M1|2"
    assert "S/R" in findings[0].message


def test_case_mismatch_tags() -> None:
    stream = build_stream(
        [
            component(1, "9003", label="ev1", extra="##A1#A2######", x=40, y=40, bx=-15, by=-3, w=9, h=15),
            component(2, "9003", label="EV1", extra="##A1#A2######", x=80, y=40, bx=-15, by=-3, w=9, h=15),
            component(3, "10050", label="K1", extra="#########", x=30, y=100, bx=-3, by=-9, w=15, h=9),
        ]
    )
    d = _analyzed(stream)
    findings = [f for f in d.lint_findings if f.code == "case_mismatch_tags"]
    assert len(findings) == 1
    assert "EV1" in findings[0].message and "ev1" in findings[0].message


def test_case_match_no_finding() -> None:
    stream = build_stream(
        [
            component(1, "9003", label="ev1", extra="##A1#A2######", x=40, y=40, bx=-15, by=-3, w=9, h=15),
            component(2, "8012", label="-a0", extra="##13#14######", x=80, y=40, bx=-18, by=-3, w=6, h=15),
        ]
    )
    d = _analyzed(stream)
    assert "case_mismatch_tags" not in _codes(d)


def test_solenoid_shared_across_cylinders() -> None:
    stream = build_stream(
        [
            cylinder(1, "10501", label="-A", extra="##50#50#-a0##-a1#-a0##-a1#ev1",
                     x=100, y=20, bx=-18, by=-9, w=69, h=57, tail="ev2"),
            cylinder(2, "10501", label="-B", extra="##50#50#-b0##-b1#-b0##-b1#ev2",
                     x=100, y=120, bx=-18, by=-9, w=69, h=57, tail="ev4"),
            component(3, "9003", label="ev2", extra="##A1#A2######", x=80, y=200, bx=-15, by=-3, w=9, h=15),
        ]
    )
    d = _analyzed(stream)
    findings = [f for f in d.lint_findings if f.code == "solenoid_shared_across_cylinders"]
    assert len(findings) == 1
    assert findings[0].severity == "info"
    assert "-A" in findings[0].message and "-B" in findings[0].message


def test_run_lint_direct_on_context() -> None:
    dossier = parse_stream("pp.cad", plc_pneumatic_project())
    ctx = LintContext(
        components=dossier.components,
        wires=dossier.wires,
        nets=dossier.nets,
        equations=[],
        plc_io=[],
        pneumatic_links=[],
    )
    findings = run_lint(ctx)
    assert all(f.code in {fn.__name__ for fn in LINT_RULES} for f in findings)
