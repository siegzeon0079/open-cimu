"""Synthetic English-only unit tests for pneumatic valve-mode decoding and sequence extraction."""

from __future__ import annotations

from open_cimu.export import export_sequence_csv
from open_cimu.model import (
    CadComponent,
    PlcIoChannel,
    PneumaticSequence,
    PneumaticStep,
    ProjectDossier,
    RungEquation,
)
from open_cimu.parser_cad import parse_record
from open_cimu.plc_xref import build_xrefs
from open_cimu.pneumatic_seq import eval_bool_expr, extract_pneumatic_sequence
from open_cimu.render_html import render_dossier_html


def _cyl_tokens(type_code: str, tag: str, valve_code: str, tail: str, ext_sol: str = "ev1") -> list[str]:
    # 26-token cylinder record: [0]=rec_id, [1]=type#tag#..., [2..10]=9 flags,
    # [11..18]=coords, [19]=valve_code, [20..23]=misc, [24]=net1, [25]=net2#tail
    type_field = f"{type_code}#{tag}#100#100#a0##a1###{ext_sol}#"
    # Pad type_parts so [1]=tag, [3]=100, [4]=100, [5]=a0, [7]=a1, [11]=ext_sol
    parts = [type_code, tag, "", "100", "100", "a0", "", "a1", "", "", "", ext_sol]
    type_field = "#".join(parts)
    tokens = ["1", type_field] + ["0"] * 9 + ["10", "20", "0", "0", "10", "20", "40", "40"]
    tokens.append(valve_code)  # tokens[19]
    tokens.extend(["0", "0", "0", "0", "1", f"2#{tail}"])
    return tokens


def test_valve_mode_decoding_and_monostable_xref() -> None:
    mono32 = parse_record(_cyl_tokens("10500", "A", "0", "-A-"))
    assert mono32.params["valve_code"] == "0"
    assert mono32.params["valve_type"] == "monostable_3_2"

    # Monostable 5/2 with stale tail_extra "ev2" must NOT link ev2 as active retract solenoid
    mono52 = parse_record(_cyl_tokens("10501", "A", "1", "ev2", ext_sol="ev1"))
    assert mono52.params["valve_code"] == "1"
    assert mono52.params["valve_type"] == "monostable_5_2"

    bistable = parse_record(_cyl_tokens("10501", "B", "6", "ev4", ext_sol="ev3"))
    assert bistable.params["valve_code"] == "6"
    assert bistable.params["valve_type"] == "bistable_5_2"

    unknown = parse_record(_cyl_tokens("10501", "C", "9", "ev6", ext_sol="ev5"))
    assert unknown.params["valve_type"] == "unknown"

    # Verify plc_xref skips stale ev2 on monostable_5_2
    ev2_sol = CadComponent(idx=10, type_code="10080", label="ev2")
    _io, links = build_xrefs([mono52, ev2_sol], [], [])
    assert not any(pl.device_label == "ev2" for pl in links)


def test_bool_eval_with_ton_passthrough() -> None:
    env = {"I1": True, "I2": False, "K1": True}
    assert eval_bool_expr("I1 AND NOT I2", env) is True
    assert eval_bool_expr("TON(T1, IN=I1 AND K1, PT=2s)", env) is True
    assert eval_bool_expr("TON(T1, IN=I2 OR NOT K1, PT=2s)", env) is False


def test_monostable_single_cylinder_cycle() -> None:
    cyl_a = CadComponent(
        idx=1,
        type_code="10501",
        label="A",
        params={
            "tag": "A",
            "valve_type": "monostable_5_2",
            "extend_solenoid": "ev1",
            "retract_solenoid": "stale_ev2",
            "retracted_limit": "a0",
            "extended_limit": "a1",
        },
    )
    dossier = ProjectDossier(
        components=[cyl_a],
        plc_io=[
            PlcIoChannel(terminal="I1", direction="input", field_device="s1", mapped=True),
            PlcIoChannel(terminal="I2", direction="input", field_device="a0", mapped=True),
            PlcIoChannel(terminal="I3", direction="input", field_device="a1", mapped=True),
            PlcIoChannel(terminal="Q1", direction="output", field_device="ev1", mapped=True),
        ],
        equations=[
            RungEquation(coil_label="K1", coil_kind="S", expression="I1 AND I2", solved=True),
            RungEquation(coil_label="K1", coil_kind="R", expression="I3", solved=True),
            RungEquation(coil_label="Q1", coil_kind="=", expression="K1", solved=True),
        ],
    )
    seq = extract_pneumatic_sequence(dossier)
    assert seq.notation == "A+ -> A-"
    assert seq.trigger_input == "I1 (s1)"
    assert len(seq.steps) == 2


def test_bistable_two_cylinder_sequence_and_simultaneous_parallel_sr() -> None:
    cyl_a = CadComponent(
        idx=1,
        type_code="10501",
        label="A",
        params={
            "tag": "A",
            "valve_type": "bistable_5_2",
            "extend_solenoid": "ev1",
            "retract_solenoid": "ev2",
            "retracted_limit": "a0",
            "extended_limit": "a1",
        },
    )
    cyl_b = CadComponent(
        idx=2,
        type_code="10501",
        label="B",
        params={
            "tag": "B",
            "valve_type": "bistable_5_2",
            "extend_solenoid": "ev3",
            "retract_solenoid": "ev4",
            "retracted_limit": "b0",
            "extended_limit": "b1",
        },
    )
    dossier = ProjectDossier(
        components=[cyl_a, cyl_b],
        plc_io=[
            PlcIoChannel(terminal="I1", direction="input", field_device="s1", mapped=True),
            PlcIoChannel(terminal="I2", direction="input", field_device="a0", mapped=True),
            PlcIoChannel(terminal="I3", direction="input", field_device="a1", mapped=True),
            PlcIoChannel(terminal="I4", direction="input", field_device="b0", mapped=True),
            PlcIoChannel(terminal="I5", direction="input", field_device="b1", mapped=True),
            PlcIoChannel(terminal="Q1", direction="output", field_device="ev1", mapped=True),
            PlcIoChannel(terminal="Q2", direction="output", field_device="ev2", mapped=True),
            PlcIoChannel(terminal="Q3", direction="output", field_device="ev3", mapped=True),
            PlcIoChannel(terminal="Q4", direction="output", field_device="ev4", mapped=True),
        ],
        equations=[
            RungEquation(coil_label="K1", coil_kind="S", expression="I1 AND I2 AND I4", solved=True),
            RungEquation(coil_label="K1", coil_kind="R", expression="I3 AND I5", solved=True),
            RungEquation(coil_label="K2", coil_kind="S", expression="I3 AND I5", solved=True),
            RungEquation(coil_label="K2", coil_kind="R", expression="I2 AND I5", solved=True),
            RungEquation(coil_label="K3", coil_kind="S", expression="I2 AND I5", solved=True),
            RungEquation(coil_label="K3", coil_kind="R", expression="I2 AND I4", solved=True),
            RungEquation(coil_label="Q1", coil_kind="=", expression="K1", solved=True),
            RungEquation(coil_label="Q3", coil_kind="=", expression="K1", solved=True),
            RungEquation(coil_label="Q2", coil_kind="=", expression="K2", solved=True),
            RungEquation(coil_label="Q4", coil_kind="=", expression="K3", solved=True),
        ],
    )
    seq = extract_pneumatic_sequence(dossier)
    assert seq.notation == "(A+B+) -> A- -> B-"
    assert seq.cyclic is False
    assert len(seq.steps) == 3


def test_non_pneumatic_sheet_and_csv_html_export() -> None:
    empty_dossier = ProjectDossier()
    assert extract_pneumatic_sequence(empty_dossier).notation == ""

    dossier = ProjectDossier(
        source="demo.cad",
        pneumatic_sequence=PneumaticSequence(
            notation="A+ -> A-",
            trigger_input="I1 (s1)",
            cyclic=True,
            cylinders=[{"tag": "A", "valve_type": "monostable_5_2"}],
            steps=[
                PneumaticStep(
                    step_index=1,
                    actions=["=A+"],
                    notation="A+",
                    active_outputs=["Q1"],
                    active_relays=["K1"],
                    limit_states={"I2": False, "I3": True},
                )
            ],
        ),
    )
    csv_text = export_sequence_csv(dossier)
    assert "'=A+" in csv_text
    assert "step_index,notation,actions" in csv_text

    html = render_dossier_html([dossier])
    assert "Pneumatic Sequence of Motion" in html
    assert "Download sequence.csv" in html
    assert "innerHTML" not in html


def test_leading_dash_cylinder_tags_normalized() -> None:
    cyl_a = CadComponent(
        idx=1,
        type_code="10501",
        label="-A",
        params={
            "tag": "-A",
            "valve_type": "bistable_5_2",
            "extend_solenoid": "ev1",
            "retract_solenoid": "ev2",
            "retracted_limit": "a0",
            "extended_limit": "a1",
        },
    )
    cyl_b = CadComponent(
        idx=2,
        type_code="10501",
        label="-B",
        params={
            "tag": "-B",
            "valve_type": "bistable_5_2",
            "extend_solenoid": "ev3",
            "retract_solenoid": "ev4",
            "retracted_limit": "b0",
            "extended_limit": "b1",
        },
    )
    dossier = ProjectDossier(
        components=[cyl_a, cyl_b],
        plc_io=[
            PlcIoChannel(terminal="I1", direction="input", field_device="s1", mapped=True),
            PlcIoChannel(terminal="I2", direction="input", field_device="a0", mapped=True),
            PlcIoChannel(terminal="I3", direction="input", field_device="a1", mapped=True),
            PlcIoChannel(terminal="I4", direction="input", field_device="b0", mapped=True),
            PlcIoChannel(terminal="I5", direction="input", field_device="b1", mapped=True),
            PlcIoChannel(terminal="Q1", direction="output", field_device="ev1", mapped=True),
            PlcIoChannel(terminal="Q2", direction="output", field_device="ev2", mapped=True),
            PlcIoChannel(terminal="Q3", direction="output", field_device="ev3", mapped=True),
            PlcIoChannel(terminal="Q4", direction="output", field_device="ev4", mapped=True),
        ],
        equations=[
            RungEquation(coil_label="K1", coil_kind="S", expression="I1 AND I2 AND I4", solved=True),
            RungEquation(coil_label="K1", coil_kind="R", expression="I3 AND I4", solved=True),
            RungEquation(coil_label="K2", coil_kind="S", expression="I3 AND I4", solved=True),
            RungEquation(coil_label="K2", coil_kind="R", expression="I2 AND I5", solved=True),
            RungEquation(coil_label="Q1", coil_kind="=", expression="K1", solved=True),
            RungEquation(coil_label="Q2", coil_kind="=", expression="K2", solved=True),
            RungEquation(coil_label="Q3", coil_kind="=", expression="K2", solved=True),
        ],
    )
    seq = extract_pneumatic_sequence(dossier)
    assert seq.notation == "A+ -> (A-B+)"
    assert "-A+" not in seq.notation
    assert "--" not in seq.notation
