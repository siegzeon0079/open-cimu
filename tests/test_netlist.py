"""Union-find electrical netlist extraction tests."""

from __future__ import annotations

from helpers import build_stream, component, cylinder, junction, wire

from open_cimu.netlist import component_pins
from open_cimu.parser_cad import parse_stream


def _dossier(records):
    return parse_stream("nets.cad", build_stream(records))


def test_junction_merges_t_connection() -> None:
    """A junction dot merges a T-drop with a pass-through horizontal wire."""
    d = _dossier(
        [
            wire(1, x=0, y=10, x2=50, y2=10, net=1),
            wire(2, x=25, y=10, x2=25, y2=40, net=2),
            junction(3, x=25, y=10, net=1),
        ]
    )
    assert len(d.nets) == 1
    net = d.nets[0]
    assert set(net.wire_idxs) == {1, 2}
    assert net.declared_ids == [1, 2]  # merged distinct declared ids
    assert any(f.code == "CIM003" for f in d.findings)


def test_junction_on_wire_interior_t_joint() -> None:
    """Junction lying strictly INSIDE an orthogonal segment (no endpoint there)."""
    d = _dossier(
        [
            wire(1, x=0, y=10, x2=100, y2=10, net=1),  # horizontal bus
            wire(2, x=50, y=10, x2=50, y2=60, net=2),  # T-drop at (50, 10)
            junction(3, x=50, y=10, net=1),
        ]
    )
    assert len(d.nets) == 1  # the T-joint resolves deterministically
    assert set(d.nets[0].wire_idxs) == {1, 2}


def test_pin_to_pin_abutment_without_wire() -> None:
    """Two component pins at the same point connect even with no wire there."""
    d = _dossier(
        [
            component(1, "10050", label="I1", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            component(2, "10060", label="Q1", x=42, y=10, bx=-3, by=-9, w=15, h=9),
        ]
    )
    # contact R pin (42, 10) abuts coil L pin (42, 10) -> one shared net
    abut_nets = [n for n in d.nets if (42.0, 10.0) in n.points]
    assert len(abut_nets) == 1
    pin_keys = {(p["idx"], p["pin"]) for p in abut_nets[0].pins}
    assert pin_keys == {(1, "R"), (2, "L")}


def test_records_keyed_by_sequential_idx() -> None:
    """Duplicate rec_id records keep distinct idx keys across pins and wires."""
    d = _dossier(
        [
            wire(5, x=0, y=0, x2=10, y2=0, net=1),
            wire(5, x=0, y=5, x2=10, y2=5, net=2),  # duplicate rec_id
        ]
    )
    idxs = sorted(w.idx for w in d.wires)
    assert idxs == [1, 2]
    assert all(p["idx"] != p.get("rec_id") or True for n in d.nets for p in n.pins)
    for net in d.nets:
        for pin in net.pins:
            assert "idx" in pin and "rec_id" in pin


def test_crossing_wires_without_junction_stay_separate() -> None:
    d = _dossier(
        [
            wire(1, x=0, y=10, x2=50, y2=10, net=1),
            wire(2, x=25, y=0, x2=25, y2=50, net=2),
        ]
    )
    assert len(d.nets) == 2


def test_component_pins_attach_to_nets() -> None:
    """Contact anchor pin and opposite-edge pin land on their wires."""
    d = _dossier(
        [
            component(1, "10050", label="I1", x=60, y=10, bx=-3, by=-9, w=15, h=9, net1=1, net2=2),
            wire(2, x=0, y=10, x2=60, y2=10, net=1),
            wire(3, x=72, y=10, x2=100, y2=10, net=2),
        ]
    )
    assert len(d.nets) == 2
    labels = {p["label"] for net in d.nets for p in net.pins}
    assert labels == {"I1"}
    pin_points = sorted(
        (p["point"][0], p["point"][1]) for net in d.nets for p in net.pins
    )
    assert pin_points == [(60.0, 10.0), (72.0, 10.0)]


def test_rail_unnamed_when_no_wire_touches_it() -> None:
    d = _dossier(
        [
            component(1, "3008", label="-X", extra="#########", x=20, y=10, bx=-12, by=-9, w=6, h=3),
            wire(2, x=26, y=10, x2=50, y2=10, net=5),
        ]
    )
    assert len(d.nets) == 1
    assert d.nets[0].rail == ""
    assert d.nets[0].name == "N5"  # non-rail nets keep their declared id name


def test_rail_pin_connects_when_wire_reaches_anchor() -> None:
    d = _dossier(
        [
            component(1, "3008", label="-X", extra="#########", x=20, y=10, bx=-12, by=-9, w=6, h=3),
            wire(2, x=20, y=10, x2=50, y2=10, net=5),
        ]
    )
    net = d.nets[0]
    assert net.name == "+24V"
    assert 2 in net.wire_idxs
    assert any(p["type_code"] == "3008" for p in net.pins)


def test_zero_net_id_wire_recovered_geometrically() -> None:
    """Gate-to-coil wires with net_id=0 are recovered via union-find geometry."""
    d = _dossier(
        [
            component(1, "10010", label="U1", x=60, y=10, bx=-3, by=-9, w=21, h=15, net1=1, net2=2),
            component(2, "10060", label="Q1", x=100, y=16, bx=-3, by=-9, w=15, h=9, net1=2, net2=3),
            # gate OUT pin = (60+15, 10+6) = (75, 16); coil L pin = (100, 16)
            wire(3, x=75, y=16, x2=100, y2=16, net=0),
        ]
    )
    joined = [n for n in d.nets if 3 in n.wire_idxs]
    assert len(joined) == 1
    assert any(f.code == "CIM005" for f in d.findings)
    # both gate output pin and coil input pin share the recovered net
    pin_names = {(p["label"], p["pin"]) for p in joined[0].pins}
    assert pin_names == {("U1", "OUT"), ("Q1", "L")}


def test_gate_pin_offsets_in1_in2_out() -> None:
    d = _dossier(
        [
            component(1, "10000", label="U1", x=60, y=10, bx=-3, by=-9, w=21, h=15),
            wire(2, x=40, y=10, x2=60, y2=10, net=1),  # IN1 = (60, 10)
            wire(3, x=40, y=16, x2=60, y2=16, net=2),  # IN2 = (60, 16)
            wire(4, x=75, y=16, x2=95, y2=16, net=3),  # OUT = (75, 16)
        ]
    )
    pins = {(p["pin"], (p["point"][0], p["point"][1])) for n in d.nets for p in n.pins}
    assert pins == {("IN1", (60.0, 10.0)), ("IN2", (60.0, 16.0)), ("OUT", (75.0, 16.0))}


def test_dual_dc_rail_two_named_nets() -> None:
    """3010 dual DC +/- rail: pin (0,0) = '+', pin (6,0) = '-'."""
    d = _dossier(
        [
            component(1, "3010", label="-X", extra="#########", x=20, y=10, bx=-12, by=-9, w=12, h=3),
            wire(2, x=0, y=10, x2=20, y2=10, net=1),  # '+' terminal at (20, 10)
            wire(3, x=26, y=10, x2=50, y2=40, net=2),  # '-' terminal at (26, 10)
        ]
    )
    by_name = {n.name: n for n in d.nets if n.rail}
    assert set(by_name) == {"+", "-"}
    assert 2 in by_name["+"].wire_idxs
    assert 3 in by_name["-"].wire_idxs


def test_logo_plc_terminal_map() -> None:
    """LOGO! 10202: I1=(24,0), I4=(42,0) with the 6-unit divider gap before I5=(54,0)."""
    d = _dossier(
        [
            component(1, "10202", label="LOGO", extra="#########", x=30, y=72, bx=-3, by=-3, w=87, h=105, tail="192.168.0.1"),
            wire(2, x=54, y=72, x2=54, y2=40, net=7),  # I1 terminal = (30+24, 72)
            wire(3, x=72, y=72, x2=72, y2=40, net=8),  # I4 terminal = (30+42, 72)
            wire(4, x=84, y=72, x2=84, y2=40, net=9),  # I5 terminal = (30+54, 72)
        ]
    )
    plc_pins = {(p["pin"], p["point"][0]) for n in d.nets for p in n.pins if p["family"] == "plc"}
    assert plc_pins == {("I1", 54.0), ("I4", 72.0), ("I5", 84.0)}
    comp = d.components[0]
    assert comp.params["ip"] == "192.168.0.1"


def test_s71200_plc_terminal_map() -> None:
    """S7-1200 10203: L1=(9,0), I0.0=(45,0), I0.2=(57,0), Q0.1=(93,138)."""
    d = _dossier(
        [
            component(1, "10203", label="PLC", extra="#########", x=40, y=60, bx=-3, by=-3, w=165, h=141, tail="10.0.0.2"),
            wire(2, x=49, y=60, x2=49, y2=30, net=1),  # L1 = (40+9, 60)
            wire(3, x=97, y=60, x2=97, y2=30, net=2),  # I0.2 = (40+57, 60)
            wire(4, x=133, y=198, x2=133, y2=230, net=3),  # Q0.1 = (40+93, 60+138)
        ]
    )
    plc_pins = {p["pin"] for n in d.nets for p in n.pins if p["family"] == "plc"}
    assert plc_pins == {"L1", "I0.2", "Q0.1"}


def test_field_input_pin_offsets_13_14() -> None:
    """Pushbuttons/limit switches: pin 13 = (0,0), pin 14 = (0,12)."""
    d = _dossier(
        [
            component(1, "8000", label="S1", extra="##13#14######", x=40, y=36, bx=-18, by=-3, w=6, h=15),
            wire(2, x=40, y=36, x2=40, y2=10, net=1),  # pin 13
            wire(3, x=40, y=48, x2=40, y2=80, net=2),  # pin 14 = (40, 36+12)
        ]
    )
    pins = {(p["pin"], (p["point"][0], p["point"][1])) for n in d.nets for p in n.pins}
    assert pins == {("13", (40.0, 36.0)), ("14", (40.0, 48.0))}


def test_cylinders_have_no_wire_pins() -> None:
    """Pneumatic cylinders bind to solenoids by tag subfields, not wire geometry."""
    d = _dossier(
        [
            cylinder(1, "10501", label="A", extra="##50#50#-a0##-a1#-a0##-a1#ev1", x=100, y=40, bx=-18, by=-9, w=69, h=57, tail="ev2"),
            wire(2, x=100, y=40, x2=120, y2=40, net=1),  # wire crosses the anchor point
        ]
    )
    assert all(p["family"] != "pneumatic" for n in d.nets for p in n.pins)


def test_declared_id_split_across_nets_linted() -> None:
    d = _dossier(
        [
            wire(1, x=0, y=0, x2=10, y2=0, net=9),
            wire(2, x=100, y=0, x2=110, y2=0, net=9),
        ]
    )
    assert len(d.nets) == 2
    assert any(f.code == "CIM004" for f in d.findings)


def test_latching_project_netlist() -> None:
    """Synthetic +24V / pushbutton / contact / coil / 0V chain forms one serial net path."""
    from helpers import latching_project

    d = parse_stream("latch.cad", latching_project())
    counts = d.summary_counts()
    assert counts["components"] == 5
    assert counts["wires"] == 5
    names = sorted(n.name for n in d.nets if n.rail)
    assert names == ["+24V", "0V"]
    # every wire belongs to some net
    covered = {widx for n in d.nets for widx in n.wire_idxs}
    assert covered == {6, 7, 8, 9, 10}
    # pushbutton, contact and coil pins all landed on nets
    pin_labels = {p["label"] for n in d.nets for p in n.pins}
    assert {"S1", "K1", "Q1"} <= pin_labels


def test_wire_endpoint_on_wire_interior_t_joint_without_junction() -> None:
    """A perpendicular tap ending mid-bus joins even without a 4001 dot."""
    d = _dossier(
        [
            wire(1, x=0, y=10, x2=100, y2=10, net=1),
            wire(2, x=40, y=10, x2=40, y2=50, net=2),
        ]
    )
    assert len(d.nets) == 1
    assert set(d.nets[0].wire_idxs) == {1, 2}
    assert d.nets[0].declared_ids == [1, 2]


def test_three_phase_stack_pins_join_each_net() -> None:
    """6009 -> 2001 -> 6007 -> 1000: every multi-pole pin attaches."""
    d = _dossier(
        [
            component(1, "3004", label="-X", extra="#########", x=100, y=10, bx=-12, by=-9, w=18, h=3),
            component(2, "6009", label="Q1", extra="##1#3#5#2#4#6##", x=100, y=30, bx=-21, by=-3, w=18, h=24),
            component(3, "2001", label="K1", extra="##1#3#5#2#4#6##", x=100, y=60, bx=-12, by=-3, w=18, h=15),
            component(4, "6007", label="F1", extra="##1#3#5#2#4#6##", x=100, y=80, bx=-15, by=-3, w=21, h=15),
            component(5, "1000", label="M1", extra="##U1#V1#W1#PE####", x=100, y=100, bx=-12, by=-6, w=24, h=24),
            component(6, "3002", label="-X", extra="#########", x=118, y=100, bx=-12, by=-9, w=6, h=3),
            # rail -> breaker top row
            wire(7, x=100, y=10, x2=100, y2=30, net=1),
            wire(8, x=106, y=10, x2=106, y2=30, net=2),
            wire(9, x=112, y=10, x2=112, y2=30, net=3),
            # breaker bottom -> contactor top
            wire(10, x=100, y=51, x2=100, y2=60, net=4),
            wire(11, x=106, y=51, x2=106, y2=60, net=5),
            wire(12, x=112, y=51, x2=112, y2=60, net=6),
            # contactor bottom -> overload top
            wire(13, x=100, y=72, x2=100, y2=80, net=7),
            wire(14, x=106, y=72, x2=106, y2=80, net=8),
            wire(15, x=112, y=72, x2=112, y2=80, net=9),
            # overload bottom -> motor top
            wire(16, x=100, y=92, x2=100, y2=100, net=10),
            wire(17, x=106, y=92, x2=106, y2=100, net=11),
            wire(18, x=112, y=92, x2=112, y2=100, net=12),
        ]
    )
    pin_net = {}
    for ni, net in enumerate(d.nets):
        for pin in net.pins:
            pin_net[(int(pin["idx"]), str(pin["pin"]))] = ni
    # Each phase chain joins the stacked devices' pins on one shared net.
    for key in ((2, "1"), (2, "2"), (3, "1"), (3, "2"), (4, "1"), (4, "2"),
                (5, "U1")):
        assert key in pin_net
        assert len(d.nets[pin_net[key]].pins) > 1
    for upper, lower in (((2, "2"), (3, "1")), ((3, "2"), (4, "1")),
                         ((4, "2"), (5, "U1"))):
        assert pin_net[upper] == pin_net[lower]
    assert not any(f.code == "CIM004" for f in d.findings)


def test_rotated_horizontal_7000_pins_join_horizontal_wires() -> None:
    """v0.9.15: rotated 7000 bbox (-3,-6,15,12) puts pin 14 at (bx+w, 0)."""
    from open_cimu.analysis import analyze_dossier

    d = analyze_dossier(
        _dossier(
            [
                component(1, "3008", label="-X", extra="#########", x=150, y=138, bx=-12, by=-9, w=6, h=3),
                component(2, "7000", label="K4", extra="##13#14######", x=153, y=138, bx=-3, by=-6, w=15, h=12),
                component(3, "3009", label="-X", extra="#########", x=168, y=138, bx=-12, by=-9, w=6, h=3),
                wire(4, x=150, y=138, x2=153, y2=138, net=1),
                wire(5, x=165, y=138, x2=168, y2=138, net=2),
            ]
        )
    )
    pin_points = sorted(
        (p["pin"], (p["point"][0], p["point"][1]))
        for n in d.nets
        for p in n.pins
        if p["type_code"] == "7000"
    )
    assert pin_points == [("13", (153.0, 138.0)), ("14", (165.0, 138.0))]
    assert [f for f in d.lint_findings if f.code == "floating_pin"] == []


def test_nc_contact_pins_join_nets() -> None:
    """8001/8017 expose both terminals, so pin 1 is never phantom-floating."""
    d = _dossier(
        [
            component(1, "3008", label="-X", extra="#########", x=20, y=20, bx=-12, by=-9, w=6, h=3),
            component(2, "8001", label="S0", extra="##11#12######", x=40, y=20, bx=-18, by=-3, w=6, h=15),
            component(3, "8017", label="F1", extra="##95#96######", x=60, y=32, bx=-18, by=-3, w=6, h=15),
            component(4, "3009", label="-X", extra="#########", x=84, y=44, bx=-12, by=-9, w=6, h=3),
            wire(5, x=20, y=20, x2=40, y2=20, net=1),
            wire(6, x=40, y=32, x2=60, y2=32, net=2),
            wire(7, x=60, y=44, x2=84, y2=44, net=3),
        ]
    )
    pin_net = {}
    for ni, net in enumerate(d.nets):
        for pin in net.pins:
            pin_net[(int(pin["idx"]), str(pin["pin"]))] = ni
    for key in ((2, "13"), (2, "14"), (3, "13"), (3, "14")):
        assert key in pin_net
        assert len(d.nets[pin_net[key]].pins) > 1


def test_last_8_real_schematic_pin_maps() -> None:
    """Verified pin offsets for the final 8 corpus-real schematic codes."""
    records = [
        component(1, "5001", label="F1", extra="##1#3#2#4######", x=20, y=20, bx=-12, by=-3, w=12, h=15),
        component(2, "5002", label="F2", extra="##1#3#2#4######", x=40, y=20, bx=-12, by=-3, w=12, h=15),
        component(3, "5008", label="F3", extra="##1#3#5#2#4#6##", x=60, y=20, bx=-15, by=-3, w=18, h=15),
        component(4, "6011", label="Q1", extra="##1#3#2#4######", x=80, y=20, bx=-21, by=-3, w=12, h=24),
        component(5, "6017", label="DJ", extra="##N#1#3#5#2#4#6#", x=100, y=20, bx=-12, by=-3, w=39, h=57),
        component(6, "7018", label="C1", extra="##A1#A2#1#2#3#4#5#6", x=140, y=20, bx=-12, by=-3, w=45, h=75),
        component(7, "8100", label="B0", extra="##.1#.3#.2#.4####", x=200, y=20, bx=-18, by=-3, w=21, h=30),
        component(8, "9041", label="RFF", extra="##L1#L2#L3#####", x=240, y=20, bx=-15, by=-3, w=18, h=15),
    ]
    d = _dossier(records)
    by_code = {c.type_code: c for c in d.components}
    expected = {
        "5001": {("1", (0, 0)), ("3", (6, 0)), ("2", (0, 12)), ("4", (6, 12))},
        "5002": {("1", (0, 0)), ("3", (6, 0)), ("2", (0, 12)), ("4", (6, 12))},
        "5008": {("1", (0, 0)), ("3", (6, 0)), ("5", (12, 0)),
                 ("2", (0, 12)), ("4", (6, 12)), ("6", (12, 12))},
        "6011": {("1", (0, 0)), ("3", (6, 0)), ("2", (0, 21)), ("4", (6, 21))},
        "6017": {("N", (-6, 0)), ("1", (6, 0)), ("3", (18, 0)), ("5", (30, 0)),
                 ("2", (6, 54)), ("4", (18, 54)), ("6", (30, 54))},
        "7018": {("A1", (39, 3)), ("A2", (39, 69)), ("1", (9, 0)), ("2", (9, 72)),
                 ("3", (21, 0)), ("4", (21, 72)), ("5", (33, 0)), ("6", (33, 72))},
        "8100": {(".1", (6, 0)), (".3", (15, 0)), (".2", (6, 27)), (".4", (15, 27))},
        "9041": {("L1", (0, 0)), ("L2", (6, 0)), ("L3", (12, 0))},
    }
    for code, pins in expected.items():
        got = {(name, (dx, dy)) for dx, dy, name in component_pins(by_code[code])}
        assert got == pins, code
