"""Ladder/FBD rung Boolean/ST solver tests (series, parallel, seal-in, FBD, TON, S/R)."""

from __future__ import annotations

from helpers import (
    abutment_project,
    cycle_rung,
    duplicate_recid_rung,
    fbd_and_rung,
    fbd_or_into_and_rung,
    nc_series_rung,
    seal_in_rung,
    series_rung,
    set_reset_rungs,
    ton_rung,
)

from open_cimu.analysis import analyze_dossier
from open_cimu.logic_solver import DRIVER_HANDLERS, solve_rungs
from open_cimu.parser_cad import parse_stream


def _solve(stream: str):
    dossier = parse_stream("fixture.cad", stream)
    return dossier, solve_rungs(dossier.components, dossier.nets)


def test_handler_registry_covers_all_logic_blocks() -> None:
    assert set(DRIVER_HANDLERS) == {
        "10050", "10051", "8000", "8004", "8008", "8012",
        "10000", "10010", "10066",
    }


def test_series_rung() -> None:
    _, equations = _solve(series_rung())
    assert len(equations) == 1
    eq = equations[0]
    assert eq.solved
    assert eq.st == "Q1 := I1 AND I2;"
    assert eq.expression == "I1 AND I2"
    assert eq.coil_kind == "="
    assert [el["label"] for el in eq.elements] == ["I1", "I2"]
    assert all(el["role"] == "contact" for el in eq.elements)


def test_seal_in_rung_parallel_branch() -> None:
    _, equations = _solve(seal_in_rung())
    eq = equations[0]
    assert eq.solved
    assert eq.st == "Q1 := I1 OR Q1;"
    assert {el["label"] for el in eq.elements} == {"I1", "Q1"}


def test_nc_contact_not_semantics() -> None:
    _, equations = _solve(nc_series_rung())
    assert equations[0].st == "Q1 := I1 AND NOT I2;"


def test_fbd_and_gate() -> None:
    _, equations = _solve(fbd_and_rung())
    eq = equations[0]
    assert eq.solved
    assert eq.st == "Q1 := I1 AND I2;"
    assert {el["role"] for el in eq.elements} == {"contact", "gate"}


def test_fbd_or_into_and_nesting() -> None:
    _, equations = _solve(fbd_or_into_and_rung())
    eq = equations[0]
    assert eq.solved
    assert eq.st == "Q1 := I3 AND (I1 OR I2);"


def test_ton_timer_format() -> None:
    _, equations = _solve(ton_rung())
    eq = equations[0]
    assert eq.solved
    assert eq.st == "Q1 := TON(T1, IN=I1, PT=3);"
    assert any(el["role"] == "timer" for el in eq.elements)


def test_set_and_reset_coils() -> None:
    _, equations = _solve(set_reset_rungs())
    assert [eq.st for eq in equations] == ["S(Q1, I1);", "R(Q1, I2);"]
    assert [eq.coil_kind for eq in equations] == ["S", "R"]


def test_equations_ordered_by_coil_y_then_x() -> None:
    _, equations = _solve(set_reset_rungs())
    assert [(eq.coil_y, eq.coil_x) for eq in equations] == sorted(
        (eq.coil_y, eq.coil_x) for eq in equations
    )


def test_duplicate_rec_id_records_keyed_by_idx() -> None:
    dossier = parse_stream("dup.cad", duplicate_recid_rung())
    rec_ids = [c.rec_id for c in dossier.components if c.type_code == "10050"]
    assert rec_ids == [7, 7]  # copy-paste duplicate rec_id
    idxs = [c.idx for c in dossier.components if c.type_code == "10050"]
    assert idxs == [2, 3]  # distinct sequential idx keys
    _, equations = _solve(duplicate_recid_rung())
    assert equations[0].st == "Q1 := I1 AND I2;"
    assert len({el["idx"] for el in equations[0].elements}) == 2


def test_cycle_guard_prevents_backfeed_recursion() -> None:
    _, equations = _solve(cycle_rung())
    assert len(equations) == 1
    assert equations[0].solved is False
    assert equations[0].st == ""


def test_pin_to_pin_abutment_solves() -> None:
    """Contact R pin directly abutting a coil L pin (no wire) still solves."""
    _, equations = _solve(abutment_project())
    assert equations[0].solved
    assert equations[0].st == "Q1 := I1;"


def test_latching_project_equation() -> None:
    from helpers import latching_project

    dossier = analyze_dossier(parse_stream("latch.cad", latching_project()))
    assert dossier.summary_counts()["coils_solved"] == 1
    assert dossier.equations[0].st == "Q1 := S1 AND K1;"
