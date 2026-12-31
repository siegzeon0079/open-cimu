"""Backward-compatible facade and registry for the declarative lint engine."""

from __future__ import annotations

from collections.abc import Callable

from open_cimu.lint_context import COIL_AND_LOAD_CODES as COIL_AND_LOAD_CODES  # noqa: PLC0414
from open_cimu.lint_context import FIELD_DEVICE_CODES as FIELD_DEVICE_CODES  # noqa: PLC0414
from open_cimu.lint_context import FLOATING_PIN_SKIP_CODES as FLOATING_PIN_SKIP_CODES  # noqa: PLC0414
from open_cimu.lint_context import FLOATING_PIN_SKIP_FAMILIES as FLOATING_PIN_SKIP_FAMILIES  # noqa: PLC0414
from open_cimu.lint_context import PLC_POWER_PIN_NAMES as PLC_POWER_PIN_NAMES  # noqa: PLC0414
from open_cimu.lint_context import RAIL_CODES as RAIL_CODES  # noqa: PLC0414
from open_cimu.lint_context import UNIQUE_TAG_CODES as UNIQUE_TAG_CODES  # noqa: PLC0414
from open_cimu.lint_context import LintContext
from open_cimu.lint_logic_rules import (
    case_mismatch_tags,
    duplicate_normal_coil,
    logic_input_unwired_on_plc,
    logic_output_unwired_on_plc,
    solenoid_shared_across_cylinders,
    wired_input_unused_in_logic,
    wired_output_undriven_in_logic,
)
from open_cimu.lint_structure_rules import (
    address_collision,
    duplicate_label,
    floating_pin,
    rail_without_load,
    shorted_coil,
)
from open_cimu.model import (
    CadComponent,  # noqa: F401 - compatibility re-export
    CadNet,  # noqa: F401 - compatibility re-export
    CadWire,  # noqa: F401 - compatibility re-export
    LintFinding,
    PlcIoChannel,  # noqa: F401 - compatibility re-export
    PneumaticLink,  # noqa: F401 - compatibility re-export
    RungEquation,  # noqa: F401 - compatibility re-export
)
from open_cimu.netlist import (
    PLC_CODES,  # noqa: F401 - compatibility re-export
    component_pins,  # noqa: F401 - compatibility re-export
)

LintRuleFn = Callable[[LintContext], list[LintFinding]]

LINT_RULES: tuple[LintRuleFn, ...] = (
    wired_input_unused_in_logic,
    wired_output_undriven_in_logic,
    logic_input_unwired_on_plc,
    logic_output_unwired_on_plc,
    duplicate_normal_coil,
    case_mismatch_tags,
    solenoid_shared_across_cylinders,
    floating_pin,
    shorted_coil,
    rail_without_load,
    duplicate_label,
    address_collision,
)


def run_lint(ctx: LintContext) -> list[LintFinding]:
    """Run every registered rule and return the merged findings (by rule order)."""
    findings: list[LintFinding] = []
    for rule in LINT_RULES:
        findings.extend(rule(ctx))
    return findings


__all__ = ["LINT_RULES", "LintContext", "LintRuleFn", "run_lint"]
