"""Declarative lint engine tests: all 12 rules plus false-positive guards."""

from __future__ import annotations

from helpers import (
    build_stream,
    component,
    cylinder,
    latching_project,
    plc_pneumatic_project,
    series_rung,
    wire,
)

from open_cimu.analysis import analyze_dossier
from open_cimu.lint import LINT_RULES, LintContext, run_lint
from open_cimu.parser_cad import parse_stream


def _analyzed(stream: str):
    return analyze_dossier(parse_stream("fixture.cad", stream))


def _codes(dossier) -> set[str]:
    return {f.code for f in dossier.lint_findings}


def test_twelve_rules_registered_in_order() -> None:
    names = [fn.__name__ for fn in LINT_RULES]
    assert names == [
        "wired_input_unused_in_logic",
        "wired_output_undriven_in_logic",
        "logic_input_unwired_on_plc",
        "logic_output_unwired_on_plc",
        "duplicate_normal_coil",
        "case_mismatch_tags",
        "solenoid_shared_across_cylinders",
        "floating_pin",
        "shorted_coil",
        "rail_without_load",
        "duplicate_label",
        "address_collision",
    ]
    assert len(LINT_RULES) == 12  # 7 existing + 5 C2.1 structural rules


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


# ---------------------------------------------------------------------------
# C2.1 structural rules: positive triggers + negative (no-false-positive) cases
# ---------------------------------------------------------------------------

def test_floating_pin_unwired_contact_pin_triggers() -> None:
    """Contact whose R pin is wired to nothing (rail -> I1 -> dangling R pin)."""
    stream = build_stream(
        [
            component(1, "3008", label="-X", extra="#########", x=10, y=10, bx=-12, by=-9, w=6, h=3),
            component(2, "10050", label="I1", extra="#########", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            wire(3, x=10, y=10, x2=30, y2=10, net=1),  # rail -> I1.L only
        ]
    )
    d = _analyzed(stream)
    findings = [f for f in d.lint_findings if f.code == "floating_pin"]
    assert len(findings) == 1
    assert findings[0].severity == "warning"
    assert findings[0].idx == 2
    assert findings[0].detail == "I1|R"
    assert "I1" in findings[0].message and "R" in findings[0].message


def test_floating_pin_unwired_switch_pin_triggers() -> None:
    """Pushbutton with only pin 13 wired (pin 14 dangles)."""
    stream = build_stream(
        [
            component(1, "3008", label="-X", extra="#########", x=10, y=10, bx=-12, by=-9, w=6, h=3),
            component(2, "8000", label="S1", extra="##13#14######", x=40, y=10, bx=-18, by=-3, w=6, h=15),
            wire(3, x=10, y=10, x2=40, y2=10, net=1),  # rail -> S1.13 only
        ]
    )
    d = _analyzed(stream)
    findings = [f for f in d.lint_findings if f.code == "floating_pin"]
    assert len(findings) == 1
    assert findings[0].detail == "S1|14"


def test_floating_pin_net_id_zero_with_two_pins_does_not_trigger() -> None:
    """A net with net_id 0 carrying two pins is connected, NOT floating."""
    stream = build_stream(
        [
            # contact R pin abuts coil L pin directly: pin-only net (net id 0)
            component(1, "10050", label="I1", extra="#########", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            component(2, "10060", label="Q1", extra="#########", x=42, y=10, bx=-3, by=-9, w=15, h=9),
        ]
    )
    d = _analyzed(stream)
    details = {f.detail for f in d.lint_findings if f.code == "floating_pin"}
    # the two abutting pins share one net (id 0) -> connected, never floating;
    # only the genuinely unwired outer pins (contact L, coil R) are reported
    assert "I1|R" not in details
    assert "Q1|L" not in details
    assert details == {"I1|L", "Q1|R"}
    ctx = LintContext(components=d.components, wires=d.wires, nets=d.nets)
    pin_net = ctx.pin_to_net()
    assert pin_net[(1, "R")] == 0  # net id 0 is valid...
    assert pin_net[(2, "L")] == 0  # ...and shared by both abutting pins


def test_floating_pin_unused_plc_terminal_does_not_trigger() -> None:
    """LOGO! module with completely unwired I/O terminals (spares are normal)."""
    stream = build_stream(
        [
            component(1, "10202", label="LOGO", extra="#########", x=36, y=51, bx=-3, by=-3, w=87, h=105),
            component(2, "10050", label="I1", extra="#########", x=30, y=250, bx=-3, by=-9, w=15, h=9),
            component(3, "10060", label="Q1", extra="#########", x=70, y=250, bx=-3, by=-9, w=15, h=9),
        ]
    )
    d = _analyzed(stream)
    findings = [f for f in d.lint_findings if f.code == "floating_pin"]
    assert all(f.idx != 1 for f in findings)  # PLC module never flagged


def test_floating_pin_fully_wired_sheet_does_not_trigger() -> None:
    d = _analyzed(series_rung())
    assert "floating_pin" not in _codes(d)


def test_shorted_coil_same_net_terminals_triggers() -> None:
    """A wire strapping both coil terminals onto one net is a direct short."""
    stream = build_stream(
        [
            component(1, "10060", label="Q1", extra="#########", x=40, y=10, bx=-3, by=-9, w=15, h=9),
            # strap wire across the coil: L pin (40,10) and R pin (52,10)
            wire(2, x=40, y=10, x2=52, y2=10, net=1),
        ]
    )
    d = _analyzed(stream)
    findings = [f for f in d.lint_findings if f.code == "shorted_coil"]
    assert len(findings) == 1
    assert findings[0].severity == "error"
    assert findings[0].idx == 1
    assert findings[0].detail == "Q1|same_net|0"  # net id 0 is a VALID net


def test_shorted_coil_unconditional_true_rung_triggers() -> None:
    """+24V rail wired straight into the coil (no gating element) -> TRUE."""
    stream = build_stream(
        [
            component(1, "3008", label="-X", extra="#########", x=10, y=10, bx=-12, by=-9, w=6, h=3),
            component(2, "10060", label="Q1", extra="#########", x=40, y=10, bx=-3, by=-9, w=15, h=9),
            component(3, "3009", label="-X", extra="#########", x=64, y=10, bx=-12, by=-9, w=6, h=3),
            wire(4, x=10, y=10, x2=40, y2=10, net=1),  # rail -> coil L (no contact!)
            wire(5, x=52, y=10, x2=64, y2=10, net=2),  # coil R -> 0V
        ]
    )
    d = _analyzed(stream)
    assert d.equations[0].expression == "TRUE"
    findings = [f for f in d.lint_findings if f.code == "shorted_coil"]
    assert len(findings) == 1
    assert findings[0].severity == "error"
    assert findings[0].detail == "Q1|unconditional_TRUE"
    assert findings[0].idx == 2


def test_shorted_coil_contact_gated_coil_does_not_trigger() -> None:
    d = _analyzed(series_rung())  # +24V -> I1 -> I2 -> Q1 -> 0V
    assert "shorted_coil" not in _codes(d)


def test_rail_without_load_isolated_rail_triggers() -> None:
    """A +24V rail drawn with no wires at all carries no load."""
    stream = build_stream(
        [component(1, "3008", label="-X", extra="#########", x=10, y=10, bx=-12, by=-9, w=6, h=3)]
    )
    d = _analyzed(stream)
    findings = [f for f in d.lint_findings if f.code == "rail_without_load"]
    assert len(findings) == 1
    assert findings[0].severity == "info"
    assert findings[0].idx == 1
    assert findings[0].detail == "-X|3008"


def test_rail_without_load_stub_net_rail_triggers() -> None:
    """A rail wired only to a stub wire (no other component) carries no load."""
    stream = build_stream(
        [
            component(1, "3009", label="-X", extra="#########", x=10, y=10, bx=-12, by=-9, w=6, h=3),
            wire(2, x=10, y=10, x2=40, y2=10, net=1),  # dead-end wire
        ]
    )
    d = _analyzed(stream)
    findings = [f for f in d.lint_findings if f.code == "rail_without_load"]
    assert len(findings) == 1


def test_rail_without_load_connected_to_load_does_not_trigger() -> None:
    d = _analyzed(series_rung())  # rails feed contacts/coils
    assert "rail_without_load" not in _codes(d)


def test_rail_without_load_plc_supply_feed_triggers() -> None:
    """A rail feeding only the LOGO! P1/P2 supply terminals carries no load."""
    stream = build_stream(
        [
            component(1, "3001", label="-X", extra="#########", x=54, y=39, bx=-12, by=-9, w=6, h=3),
            component(2, "10202", label="LOGO", extra="#########", x=36, y=51, bx=-3, by=-3, w=87, h=105),
            wire(3, x=54, y=39, x2=54, y2=51, net=1),  # N rail -> P2 only
        ]
    )
    d = _analyzed(stream)
    findings = [f for f in d.lint_findings if f.code == "rail_without_load"]
    assert len(findings) == 1
    assert findings[0].idx == 1


def test_duplicate_label_two_solenoids_share_tag_triggers() -> None:
    stream = build_stream(
        [
            component(1, "9003", label="EV1", extra="##A1#A2######", x=40, y=40, bx=-15, by=-3, w=9, h=15),
            component(2, "9003", label="EV1", extra="##A1#A2######", x=80, y=40, bx=-15, by=-3, w=9, h=15),
        ]
    )
    d = _analyzed(stream)
    findings = [f for f in d.lint_findings if f.code == "duplicate_label"]
    assert len(findings) == 1
    assert findings[0].severity == "warning"
    assert findings[0].idx == 1
    assert findings[0].detail == "EV1|2"


def test_duplicate_label_contacts_and_rails_do_not_trigger() -> None:
    """Contacts ('K1') and rails ('-X') are excluded from the unique-tag set."""
    stream = build_stream(
        [
            component(1, "10050", label="K1", extra="#########", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            component(2, "10050", label="K1", extra="#########", x=30, y=40, bx=-3, by=-9, w=15, h=9),
            component(3, "3008", label="-X", extra="#########", x=10, y=80, bx=-12, by=-9, w=6, h=3),
            component(4, "3008", label="-X", extra="#########", x=10, y=120, bx=-12, by=-9, w=6, h=3),
        ]
    )
    d = _analyzed(stream)
    assert "duplicate_label" not in _codes(d)


def test_address_collision_two_devices_on_one_terminal_net() -> None:
    """Two pushbuttons wired onto the same LOGO! I1 terminal net."""
    stream = build_stream(
        [
            component(1, "3008", label="-X", extra="#########", x=20, y=20, bx=-12, by=-9, w=6, h=3),
            component(2, "8000", label="S1", extra="##13#14######", x=40, y=20, bx=-18, by=-3, w=6, h=15),
            component(3, "8000", label="S2", extra="##13#14######", x=70, y=20, bx=-18, by=-3, w=6, h=15),
            component(4, "10202", label="LOGO", extra="#########", x=36, y=51, bx=-3, by=-3, w=87, h=105),
            wire(5, x=20, y=20, x2=70, y2=20, net=1),  # rail bus over both 13 pins
            wire(6, x=40, y=32, x2=60, y2=32, net=2),  # S1.14 toward I1
            wire(7, x=70, y=32, x2=60, y2=32, net=2),  # S2.14 toward I1
            wire(8, x=60, y=32, x2=60, y2=51, net=2),  # into I1 = (60, 51)
        ]
    )
    d = _analyzed(stream)
    findings = [f for f in d.lint_findings if f.code == "address_collision"]
    assert len(findings) == 1
    assert findings[0].severity == "error"
    assert findings[0].idx == 4  # the PLC module record
    assert findings[0].detail == "I1|shared_net|2"


def test_address_collision_two_modules_claim_same_terminal() -> None:
    """Two LOGO! modules both wiring their own I1 terminal (duplicate address)."""
    stream = build_stream(
        [
            component(1, "3008", label="-X", extra="#########", x=20, y=20, bx=-12, by=-9, w=6, h=3),
            component(2, "8000", label="S1", extra="##13#14######", x=40, y=20, bx=-18, by=-3, w=6, h=15),
            component(3, "10202", label="LOGO1", extra="#########", x=36, y=51, bx=-3, by=-3, w=87, h=105),
            component(4, "10202", label="LOGO2", extra="#########", x=160, y=51, bx=-3, by=-3, w=87, h=105),
            wire(5, x=20, y=20, x2=40, y2=20, net=1),
            wire(6, x=40, y=32, x2=60, y2=32, net=2),
            wire(7, x=60, y=32, x2=60, y2=51, net=2),  # S1 -> LOGO1.I1
            # second module fed from the same net: tap into (60, 32)
            wire(8, x=60, y=32, x2=184, y2=32, net=2),
            wire(9, x=184, y=32, x2=184, y2=51, net=2),  # -> LOGO2.I1 = (160+24, 51)
        ]
    )
    d = _analyzed(stream)
    findings = [f for f in d.lint_findings if f.code == "address_collision"]
    assert len(findings) == 1
    assert findings[0].detail == "I1|multi_module|2"
    assert findings[0].idx == 3  # first claiming module


def test_address_collision_coil_driving_input_terminal() -> None:
    stream = build_stream(
        [
            component(1, "10202", label="LOGO", extra="#########", x=36, y=51, bx=-3, by=-3, w=87, h=105),
            component(2, "10060", label="I1", extra="#########", x=70, y=250, bx=-3, by=-9, w=15, h=9),
        ]
    )
    d = _analyzed(stream)
    findings = [f for f in d.lint_findings if f.code == "address_collision"]
    assert len(findings) == 1
    assert findings[0].severity == "error"
    assert findings[0].idx == 2
    assert findings[0].detail == "I1|coil_drives_input"


def test_address_collision_normal_one_to_one_wiring_does_not_trigger() -> None:
    d = _analyzed(plc_pneumatic_project())  # S1->I1, -a0->I2, -a1->I3, ev1->Q1...
    assert "address_collision" not in _codes(d)


def test_structural_rules_latching_project_clean() -> None:
    """The fully-wired synthetic latch produces no structural findings."""
    d = _analyzed(latching_project())
    for code in ("floating_pin", "shorted_coil", "rail_without_load",
                 "duplicate_label", "address_collision"):
        assert code not in _codes(d), code


def test_floating_pin_skips_non_electrical_codes() -> None:
    """Graphics, annotations, GRAFCET markers, and 8023 have no wire pins."""
    stream = build_stream(
        [
            component(1, "20000", label="XXX", x=10, y=10),
            component(2, "8", label="note", x=20, y=20),
            component(3, "1", label="", x=30, y=30),
            component(4, "2", label="", x=40, y=40),
            component(5, "6", label="", x=50, y=50),
            component(6, "8023", label="P1", extra="#####", x=60, y=60,
                      bx=-18, by=-6, w=6, h=6),
            component(7, "10103", label="G1", x=70, y=70),
        ]
    )
    d = _analyzed(stream)
    assert not [f for f in d.lint_findings if f.code == "floating_pin"]


def test_three_phase_stack_and_nc_contacts_have_no_pin1_floating() -> None:
    """Wired power stack and 8001/8017 contacts join cleanly (no pin-1 FP)."""
    stream = build_stream(
        [
            component(1, "3004", label="-X", extra="#########", x=100, y=10,
                      bx=-12, by=-9, w=18, h=3),
            component(2, "6009", label="Q1", extra="##1#3#5#2#4#6##", x=100, y=30,
                      bx=-21, by=-3, w=18, h=24),
            component(3, "2001", label="K1", extra="##1#3#5#2#4#6##", x=100, y=60,
                      bx=-12, by=-3, w=18, h=15),
            component(4, "6007", label="F1", extra="##1#3#5#2#4#6##", x=100, y=80,
                      bx=-15, by=-3, w=21, h=15),
            component(5, "1000", label="M1", extra="##U1#V1#W1#PE####", x=100, y=100,
                      bx=-12, by=-6, w=24, h=24),
            component(6, "3002", label="-X", extra="#########", x=118, y=100,
                      bx=-12, by=-9, w=6, h=3),
            wire(7, x=100, y=10, x2=100, y2=30, net=1),
            wire(8, x=106, y=10, x2=106, y2=30, net=2),
            wire(9, x=112, y=10, x2=112, y2=30, net=3),
            wire(10, x=100, y=51, x2=100, y2=60, net=4),
            wire(11, x=106, y=51, x2=106, y2=60, net=5),
            wire(12, x=112, y=51, x2=112, y2=60, net=6),
            wire(13, x=100, y=72, x2=100, y2=80, net=7),
            wire(14, x=106, y=72, x2=106, y2=80, net=8),
            wire(15, x=112, y=72, x2=112, y2=80, net=9),
            wire(16, x=100, y=92, x2=100, y2=100, net=10),
            wire(17, x=106, y=92, x2=106, y2=100, net=11),
            wire(18, x=112, y=92, x2=112, y2=100, net=12),
            # NC contact chain: +24V -> 8001 -> 8017 -> 0V
            component(19, "3008", label="-X", extra="#########", x=20, y=20,
                      bx=-12, by=-9, w=6, h=3),
            component(20, "8001", label="S0", extra="##11#12######", x=40, y=20,
                      bx=-18, by=-3, w=6, h=15),
            component(21, "8017", label="F1", extra="##95#96######", x=60, y=32,
                      bx=-18, by=-3, w=6, h=15),
            component(22, "3009", label="-X", extra="#########", x=84, y=44,
                      bx=-12, by=-9, w=6, h=3),
            wire(23, x=20, y=20, x2=40, y2=20, net=13),
            wire(24, x=40, y=32, x2=60, y2=32, net=14),
            wire(25, x=60, y=44, x2=84, y2=44, net=15),
        ]
    )
    d = _analyzed(stream)
    findings = [f for f in d.lint_findings if f.code == "floating_pin"]
    assert findings == []
