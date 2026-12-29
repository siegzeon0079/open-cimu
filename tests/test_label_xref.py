"""Label cross-reference builder tests: grouping, nets, connections, ordering."""

from __future__ import annotations

from helpers import (
    build_stream,
    component,
    latching_project,
    plc_pneumatic_project,
    series_rung,
    wire,
)

from open_cimu.label_xref import ROLE_BY_TYPE_CODE, build_label_xref
from open_cimu.parser_cad import parse_stream


def _xref(stream: str):
    dossier = parse_stream("fixture.cad", stream)
    dossier.xref = build_label_xref(dossier)
    return dossier


def test_multi_instance_relay_label_groups_coil_and_contacts() -> None:
    """K1 seal-in: one coil + two contacts share the label and its connections."""
    stream = build_stream(
        [
            component(1, "3008", label="-X", extra="#########", x=10, y=10, bx=-12, by=-9, w=6, h=3),
            component(2, "10050", label="I1", extra="#########", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            # two K1 contacts in parallel + one K1 coil
            component(3, "10050", label="K1", extra="#########", x=60, y=10, bx=-3, by=-9, w=15, h=9),
            component(4, "10050", label="K1", extra="#########", x=60, y=40, bx=-3, by=-9, w=15, h=9),
            component(5, "10060", label="K1", extra="#########", x=110, y=10, bx=-3, by=-9, w=15, h=9),
            component(6, "3009", label="-X", extra="#########", x=134, y=10, bx=-12, by=-9, w=6, h=3),
            wire(7, x=10, y=10, x2=30, y2=10, net=1),
            wire(8, x=42, y=10, x2=60, y2=10, net=2),
            wire(9, x=42, y=40, x2=60, y2=40, net=2),
            wire(10, x=72, y=10, x2=110, y2=10, net=3),
            wire(11, x=72, y=40, x2=72, y2=10, net=3),
            wire(12, x=122, y=10, x2=134, y2=10, net=4),
        ]
    )
    d = _xref(stream)
    xref = {x.label: x for x in d.xref}
    k1 = xref["K1"]
    assert k1.key == "k1"
    assert k1.component_count == 3
    assert k1.component_indices == [3, 4, 5]
    assert k1.families == ["ladder"]
    assert k1.type_codes == ["10050", "10060"]
    assert k1.roles == ["coil", "contact"]
    assert k1.nets  # the coil + feedback contacts touch real nets
    assert "I1" in k1.connected_labels
    assert "K1" not in k1.connected_labels  # never connected to itself
    # I1's contact shares the +24V net with the K1 feedback contact L pins
    assert "K1" in xref["I1"].connected_labels


def test_net_id_zero_pins_are_included() -> None:
    """A pin-only abutment net (net_id 0) must appear — 0 is NOT skipped as falsy."""
    stream = build_stream(
        [
            component(1, "10050", label="I1", extra="#########", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            component(2, "10060", label="Q1", extra="#########", x=42, y=10, bx=-3, by=-9, w=15, h=9),
        ]
    )
    d = _xref(stream)
    xref = {x.label: x for x in d.xref}
    # the abutment net is anonymous: net_id 0 -> display name "N0"
    assert xref["I1"].nets == ["N0"]
    assert xref["Q1"].nets == ["N0"]
    assert xref["I1"].connected_labels == ["Q1"]
    assert xref["Q1"].connected_labels == ["I1"]


def test_empty_labels_excluded_and_deterministic_sorting() -> None:
    stream = build_stream(
        [
            component(1, "10050", label="", extra="#########", x=30, y=10, bx=-3, by=-9, w=15, h=9),
            component(2, "10050", label="Zeta", extra="#########", x=30, y=40, bx=-3, by=-9, w=15, h=9),
            component(3, "10050", label="Alpha", extra="#########", x=30, y=70, bx=-3, by=-9, w=15, h=9),
            component(4, "10060", label="alpha", extra="#########", x=60, y=70, bx=-3, by=-9, w=15, h=9),
        ]
    )
    d = _xref(stream)
    labels = [x.label for x in d.xref]
    assert labels[0] == "Alpha"  # sorted by normalized key, canonical casing kept
    assert labels[1] == "Zeta"
    assert all(x.key for x in d.xref)  # no empty-label entries
    alpha = d.xref[0]
    assert alpha.component_count == 2  # "Alpha" + "alpha" group together
    assert alpha.label == "Alpha"  # first-seen occurrence defines casing


def test_rails_and_field_devices_included_with_roles() -> None:
    d = _xref(plc_pneumatic_project())
    xref = {x.label: x for x in d.xref}
    assert "S1" in xref
    assert xref["S1"].roles == ["field_input"]
    assert xref["S1"].type_codes == ["8000"]
    assert xref["ev1"].roles == ["field_output"]
    assert xref["-a0"].roles == ["field_input"]
    assert xref["-A"].roles == ["cylinder"]
    assert xref["LOGO"].roles == ["plc"]
    # ev1's net carries the Q1 terminal of the LOGO module
    assert "LOGO" in xref["ev1"].connected_labels


def test_roles_cover_all_logic_families() -> None:
    assert set(ROLE_BY_TYPE_CODE) >= {
        "10050", "10051", "10060", "10061", "10062",
        "8000", "8004", "8008", "8012", "9003", "9008",
        "1002", "10066", "10202", "10203", "10500", "10501",
    }


def test_latching_project_xref() -> None:
    d = _xref(latching_project())
    xref = {x.label: x for x in d.xref}
    assert set(xref) == {"-X", "S1", "K1", "Q1"}
    # rung chain: +24V -> S1 -> K1 -> Q1 -> 0V
    assert xref["S1"].connected_labels == ["-X", "K1"]
    assert xref["Q1"].connected_labels == ["-X", "K1"]
    assert xref["K1"].connected_labels == ["Q1", "S1"]


def test_series_rung_xref_net_names() -> None:
    d = _xref(series_rung())
    xref = {x.label: x for x in d.xref}
    # named rails appear as +24V / 0V; intermediate nets fall back to N<declared_id>
    assert "+24V" in xref["I1"].nets
    assert "0V" in xref["Q1"].nets
    assert xref["I2"].nets  # intermediate nets are never empty for wired contacts


def test_unwired_components_still_listed_with_empty_nets() -> None:
    stream = build_stream(
        [component(1, "9003", label="EV9", extra="##A1#A2######", x=40, y=40, bx=-15, by=-3, w=9, h=15)]
    )
    d = _xref(stream)
    assert len(d.xref) == 1
    assert d.xref[0].label == "EV9"
    assert d.xref[0].nets == []
    assert d.xref[0].connected_labels == []
    assert d.xref[0].component_count == 1


def test_summary_includes_xref_label_count() -> None:
    d = _xref(latching_project())
    assert d.summary_counts()["xref_labels"] == 4
    assert "xref" in d.to_dict()
