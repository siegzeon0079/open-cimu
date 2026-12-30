"""Core parser tests: 25/26-token records, trailer, catalog, graceful fallback."""

from __future__ import annotations

from helpers import build_stream, component, cylinder, wire

from open_cimu.parser_cad import (
    TYPE_CATALOG,
    parse_stream,
    parse_trailer,
    tokenize_records,
)

EXPECTED_CODES = {
    "1", "2", "3", "4", "5", "6", "8", "20000",
    "1000", "1001", "1002", "1003", "1004", "1006", "1007",
    "2000", "2001", "2006", "2008",
    "3000", "3001", "3002", "3003", "3004", "3005", "3007",
    "3008", "3009", "3010", "3011", "3012", "3013", "3014",
    "4000", "4001", "4002", "4003", "4004", "4009", "4010", "4011", "4012",
    "4018", "4019",
    "5000", "5001", "5002", "5003", "5008",
    "6000", "6001", "6002", "6003", "6006", "6007", "6008", "6009", "6010",
    "6011", "6017",
    "7000", "7001", "7004", "7005", "7006", "7007", "7008", "7009", "7018",
    "7500", "7501", "7506", "7512", "7513", "7520", "7526", "7532", "7551", "7559",
    "8000", "8001", "8004", "8005", "8008", "8009", "8011", "8012", "8013",
    "8014", "8016", "8017", "8018", "8023", "8100",
    "9000", "9003", "9004", "9005", "9008", "9009", "9013", "9041",
    "10000", "10010",
    "10050", "10051", "10060", "10061", "10062", "10063", "10066", "10067",
    "10068", "10069",
    "10100", "10101", "10102", "10103", "10106", "10108",
    "10202", "10203", "10204", "10205", "10206",
    "10500", "10501",
    "1051", "1052", "1053", "1054", "1055", "1057", "1058", "1061",
}


def test_catalog_has_all_135_verified_codes() -> None:
    assert set(TYPE_CATALOG) == EXPECTED_CODES
    assert len(TYPE_CATALOG) == 135


def test_catalog_lookup_for_last_8_real_schematic_codes() -> None:
    expected = {
        "5001": "protection",
        "5002": "protection",
        "5008": "protection",
        "6011": "protection",
        "6017": "protection",
        "7018": "contactor",
        "8100": "input",
        "9041": "output",
    }
    for code, family in expected.items():
        assert code in TYPE_CATALOG
        assert TYPE_CATALOG[code][0] == family
        assert TYPE_CATALOG[code][1]


def test_tokenize_variable_length_records() -> None:
    body = "1*10050#K1#########*0*0*0*0*0*0*0*0*10*20*0*0*-3*-9*15*9*0*0*0*1*0*5*6#" \
           "*2*4018##########*0*0*0*0*0*0*0*0*30*40*50*60*0*0*0*0*0*0*0*0*0*7*0#"
    records = tokenize_records(f"CADe_SIMU*{body}")
    assert len(records) == 2
    assert records[0][0] == "1"
    assert records[0][1] == "10050#K1#########"
    assert len(records[0]) == 25
    assert records[0][24] == "6#"
    assert records[1][1] == "4018##########"
    assert len(records[1]) == 25


def test_standard_25_token_record_fields() -> None:
    stream = build_stream(
        [
            component(
                7, "10051", label="K2", x=183, y=42, x2=0, y2=0,
                bx=-3, by=-9, w=15, h=9, net1=15, net2=19, tail="",
            )
        ]
    )
    dossier = parse_stream("std.cad", stream)
    comp = dossier.components[0]
    assert comp.rec_id == 7
    assert comp.type_code == "10051"
    assert comp.label == "K2"
    assert (comp.x, comp.y) == (183.0, 42.0)
    assert (comp.bx, comp.by, comp.w, comp.h) == (-3.0, -9.0, 15.0, 9.0)
    assert comp.net1 == 15
    assert comp.net2 == 19
    assert comp.token_count == 25
    assert comp.family == "ladder"


def test_pneumatic_26_token_record_fields() -> None:
    stream = build_stream(
        [
            cylinder(
                232, "10501", label="A", extra="##50#50#-a0##-a1#-a0##-a1#ev1",
                flags=["0", "0", "1", "0", "1", "0", "0", "0", "0"],
                x=366, y=42, x2=420, y2=42, bx=-21, by=-9, w=69, h=57,
                net1=0, net2=0, tail="ev2",
            )
        ]
    )
    dossier = parse_stream("cyl.cad", stream)
    comp = dossier.components[0]
    assert comp.type_code == "10501"
    assert comp.token_count == 26
    assert len(comp.flags) == 9
    assert (comp.x, comp.y) == (366.0, 42.0)
    assert (comp.x2, comp.y2) == (0.0, 0.0)  # stale drag residue ignored
    assert (comp.bx, comp.by, comp.w, comp.h) == (-21.0, -9.0, 69.0, 57.0)
    assert comp.tail_extra == "ev2"
    assert comp.family == "pneumatic"
    assert comp.params == {
        "tag": "A",
        "extend_speed_pct": "50",
        "retract_speed_pct": "50",
        "retracted_limit": "-a0",
        "extended_limit": "-a1",
        "extend_solenoid": "ev1",
        "retract_solenoid": "ev2",
        "valve_code": "6",
        "valve_type": "bistable_5_2",
    }


def test_cylinder_monostable_tail_tag() -> None:
    stream = build_stream(
        [
            cylinder(
                5, "10500", label="B", extra="##25#50#-b0##-b1#-b0##-b1#ev4",
                x=100, y=40, bx=-18, by=-9, w=69, h=57, tail="-B-",
            )
        ]
    )
    comp = parse_stream("mono.cad", stream).components[0]
    assert comp.params["extend_solenoid"] == "ev4"
    assert comp.params["retract_solenoid"] == "-B-"  # spring-return monostable
    assert comp.params["extend_speed_pct"] == "25"


def test_non_wire_x2_y2_drag_residue_ignored() -> None:
    stream = build_stream(
        [component(3, "10050", label="K9", x=50, y=60, x2=-279, y2=-93, bx=-3, by=-9, w=15, h=9)]
    )
    comp = parse_stream("drag.cad", stream).components[0]
    assert (comp.x, comp.y) == (50.0, 60.0)
    assert (comp.x2, comp.y2) == (0.0, 0.0)


def test_wire_and_junction_records() -> None:
    stream = build_stream(
        [
            wire(5, x=30, y=10, x2=50, y2=10, net=2),
            wire(6, x=30, y=10, x2=30, y2=10, net=2, code="4001"),
            wire(7, x=0, y=0, x2=9, y2=0, net=3, code="4000"),
            wire(8, x=0, y=5, x2=9, y2=5, net=4, code="4009"),
            wire(9, x=0, y=9, x2=9, y2=9, net=5, code="4019"),
        ]
    )
    dossier = parse_stream("wires.cad", stream)
    assert len(dossier.wires) == 5
    seg = dossier.wires[0]
    assert seg.kind == "wire"
    assert seg.role == "signal"  # 4018 = DC positive / signal / ladder
    assert (seg.x, seg.y, seg.x2, seg.y2) == (30.0, 10.0, 50.0, 10.0)
    assert seg.net_id == 2
    dot = dossier.wires[1]
    assert dot.is_junction
    assert dot.type_code == "4001"
    assert (dot.x, dot.y, dot.x2, dot.y2) == (30.0, 10.0, 30.0, 10.0)  # degenerate point
    assert dossier.wires[2].role == "phase"  # 4000 = AC phase (L)
    assert dossier.wires[3].role == "neutral"  # 4009 = AC neutral (N)
    assert dossier.wires[4].role == "negative"  # 4019 = DC negative


def test_trailer_sheet_size_and_titleblock() -> None:
    stream = build_stream(
        [component(1, "10050", label="K1")], width=279, height=210,
        date="09-Nov-2017", title="PLC TEST RIG",
    )
    dossier = parse_stream("trailer.cad", stream)
    assert dossier.sheet.width == 279.0
    assert dossier.sheet.height == 210.0
    tb = dossier.sheet.titleblock
    assert tb["date"] == "09-Nov-2017"
    assert tb["title"] == "PLC TEST RIG"
    assert tb["sheet"] == "1"
    assert tb["total_sheets"] == "1"


def test_stale_trailer_bytes_after_terminator_ignored() -> None:
    """Two real files keep stale record bytes from an older save after ***$$$&&&."""
    good = build_stream([component(1, "10050", label="K1")], width=400, height=400)
    stale = "*999*4018##########*0*0*0*0*0*0*0*0*1*2*3*4*0*0*0*0*0*0*0*0*0*9*0#"
    dossier = parse_stream("stale.cad", good + stale + "$$$&&&")
    assert dossier.sheet.width == 400.0
    assert dossier.sheet.height == 400.0
    assert dossier.sheet.titleblock["title"] == "TEST PROJECT"
    assert len(dossier.components) == 1  # stale record 999 never parsed
    assert dossier.record_count == 1


def test_parse_trailer_direct() -> None:
    sheet = parse_trailer(
        "$$$*1*1*1*2*3*0*1*0*0*400*400"
        "&&&* * * * * * *01-Jan-2026*1*2*TEST*1***$$$&&&"
    )
    assert (sheet.width, sheet.height) == (400.0, 400.0)
    assert sheet.titleblock["title"] == "TEST"
    assert sheet.titleblock["date"] == "01-Jan-2026"
    assert sheet.titleblock["sheet"] == "1"
    assert sheet.titleblock["total_sheets"] == "2"


def test_ton_timer_metadata() -> None:
    stream = build_stream(
        [component(1, "10066", label="T1", extra="##IN#Q#0#3####", x=183, y=63, bx=-3, by=-9, w=21, h=15)]
    )
    dossier = parse_stream("ton.cad", stream)
    comp = dossier.components[0]
    assert comp.pin_labels[:6] == ["", "IN", "Q", "0", "3", ""]
    assert comp.params == {"in": "IN", "q": "Q", "time_base": "0", "preset": "3"}
    assert comp.family == "ladder"


def test_ladder_timer_10068_metadata() -> None:
    """Verified against the tank-control corpus record 279 (T1, preset 3/5)."""
    stream = build_stream(
        [component(1, "10068", label="T1", extra="##IN#Q#3#5####", x=381, y=105, bx=-3, by=-9, w=21, h=15)]
    )
    dossier = parse_stream("t10068.cad", stream)
    comp = dossier.components[0]
    assert comp.mapped is True
    assert comp.family == "ladder"
    assert comp.params == {"in": "IN", "q": "Q", "time_base": "3", "preset": "5"}


def test_ladder_counter_10063_metadata() -> None:
    stream = build_stream(
        [component(1, "10063", label="C1", extra="##R#C#D#Q#5#0##", x=321, y=105, bx=-3, by=-9, w=21, h=21)]
    )
    dossier = parse_stream("ct.cad", stream)
    comp = dossier.components[0]
    assert comp.family == "ladder"
    assert comp.params == {"r": "R", "c": "C", "d": "D", "q": "Q", "preset": "5", "accum": "0"}


def test_grafcet_and_plc_strip_families() -> None:
    stream = build_stream(
        [
            component(1, "10100", label="0", extra="#########", x=21, y=42, bx=-6, by=-3, w=12, h=15),
            component(2, "10102", label="", extra="#########", x=21, y=54, bx=-6, by=-3, w=24, h=9, tail="START"),
            component(3, "10204", label="I0.1", extra="#########", x=57, y=75, bx=-12, by=-3, w=12, h=27),
            component(4, "10205", label="Q0.1", extra="#########", x=57, y=111, bx=-12, by=-3, w=12, h=27),
            component(5, "10206", label="-CLP", extra="#########", x=21, y=75, bx=-12, by=-3, w=30, h=27, tail="192.128.0.1"),
        ]
    )
    dossier = parse_stream("fam.cad", stream)
    by_code = {c.type_code: c for c in dossier.components}
    assert by_code["10100"].family == "grafcet"
    assert by_code["10102"].family == "grafcet"
    assert by_code["10102"].tail_extra == "START"
    assert by_code["10204"].family == "plc"
    assert by_code["10206"].family == "plc"
    assert by_code["10206"].params == {"ip": "192.128.0.1"}
    assert not [f for f in dossier.findings if f.code == "CIM001"]


def test_power_family_codes_map_cleanly() -> None:
    stream = build_stream(
        [
            component(1, "1051", label="R", extra="##1#3#5#2#4#6##", x=189, y=99, bx=-12, by=-3, w=18, h=18),
            component(2, "1052", label="AT", extra="##1#4#7#2#5#8#3#6#9#", x=1, y=60, bx=0, by=-12, w=-3, h=18),
            component(3, "1061", label="-G", extra="##RA#RC#IN#V#+#+#AI#0V#", x=138, y=99, bx=-12, by=-3, w=39, h=36),
        ]
    )
    dossier = parse_stream("power.cad", stream)
    for comp in dossier.components:
        assert comp.mapped is True
        assert comp.family == "power"
    assert not [f for f in dossier.findings if f.code == "CIM001"]


def test_plc_module_ip_in_tail() -> None:
    stream = build_stream(
        [component(1, "10202", label="LOGO", extra="#########", tail="192.168.000.001")]
    )
    dossier = parse_stream("plc.cad", stream)
    comp = dossier.components[0]
    assert comp.family == "plc"
    assert comp.tail_extra == "192.168.000.001"


def test_unmapped_type_code_fallback_preserves_geometry() -> None:
    stream = build_stream(
        [
            component(9, "77777", label="MYSTERY", x=11, y=22, bx=-4, by=-5, w=30, h=12, net1=3, net2=4),
            component(10, "10050", label="K1"),
        ]
    )
    dossier = parse_stream("unknown.cad", stream)
    comp = dossier.components[0]
    assert comp.mapped is False
    assert comp.family == "unknown"
    assert (comp.x, comp.y) == (11.0, 22.0)
    assert (comp.bx, comp.by, comp.w, comp.h) == (-4.0, -5.0, 30.0, 12.0)
    assert (comp.net1, comp.net2) == (3, 4)
    assert comp.label == "MYSTERY"
    codes = [f.code for f in dossier.findings if f.code == "CIM001"]
    assert codes


def test_truncated_record_linted() -> None:
    stream = "CADe_SIMU*1*10050#K1#########*0*0*0*0*0*0*0*0*10*20" \
             "*$$$*1*1*1*2*3*0*1*0*0*279*210&&&* *01-Jan-2026*1*1*T*1***$$$&&&"
    dossier = parse_stream("trunc.cad", stream)
    assert dossier.components == []
    assert any(f.code == "CIM002" for f in dossier.findings)


def test_cp1252_decoding() -> None:
    raw = build_stream([component(1, "9008", label="lamp\xe9")]).encode("cp1252")
    dossier = parse_stream("cp1252.cad", raw)
    assert dossier.components[0].label == "lamp\xe9"


def test_summary_counts() -> None:
    stream = build_stream(
        [
            component(1, "3008", label="-X", extra="#########"),
            component(2, "10060", label="Q1", extra="#########"),
            wire(3, x=0, y=0, x2=10, y2=0, net=1),
            wire(4, x=5, y=5, x2=5, y2=5, net=1, code="4001"),
        ]
    )
    counts = parse_stream("counts.cad", stream).summary_counts()
    assert counts["components"] == 2
    assert counts["wires"] == 1
    assert counts["junctions"] == 1
    assert counts["mapped_type_codes"] == 2
    assert counts["unmapped_type_codes"] == 0
    assert counts["records"] == 4
