"""Electrical structure and PLC address lint rule functions."""

from __future__ import annotations

from open_cimu.lint_context import (
    COIL_AND_LOAD_CODES,
    FIELD_DEVICE_CODES,
    FLOATING_PIN_SKIP_CODES,
    FLOATING_PIN_SKIP_FAMILIES,
    PLC_POWER_PIN_NAMES,
    RAIL_CODES,
    UNIQUE_TAG_CODES,
    LintContext,
)
from open_cimu.lint_logic_rules import _finding
from open_cimu.model import CadComponent, LintFinding, PlcIoChannel
from open_cimu.netlist import PLC_CODES, component_pins


def floating_pin(ctx: LintContext) -> list[LintFinding]:
    """Component pins wired to nothing (or to a net with no other component).

    PLC modules are skipped (spare I/O terminals are normal) and rails are
    skipped (unloaded rails are reported by ``rail_without_load`` instead).
    Pneumatic cylinders have no wire pins by contract. Non-electrical drawing
    families/codes (graphics, annotations, GRAFCET markers, and the 8023 2D
    panel element) are also skipped — they carry no electrical pins.
    """
    pin_net = ctx.pin_to_net()
    nets = ctx.net_by_id()
    findings: list[LintFinding] = []
    for comp in ctx.components:
        pins = component_pins(comp)
        if not pins:
            continue
        if comp.type_code in PLC_CODES or comp.type_code in RAIL_CODES:
            continue
        if comp.type_code in FLOATING_PIN_SKIP_CODES:
            continue
        if comp.family in FLOATING_PIN_SKIP_FAMILIES:
            continue
        for _dx, _dy, pin_name in pins:
            # CRITICAL: net ids are 0-indexed — 0 is a valid net. Test for
            # None / pin-count, never for falsiness.
            nid = pin_net.get((comp.idx, pin_name))
            if nid is not None and len(nets[nid].pins) > 1:
                continue
            name = comp.label or comp.type_code
            kind = comp.description or comp.type_code
            findings.append(
                _finding(
                    "floating_pin",
                    "warning",
                    f"{name} ({kind}) pin {pin_name} is floating "
                    "(not connected to any other component)",
                    detail=f"{name}|{pin_name}",
                    idx=comp.idx,
                )
            )
    return findings


def shorted_coil(ctx: LintContext) -> list[LintFinding]:
    """Coils / field loads shorted: both terminals on one net, or rail-driven TRUE.

    Check 1: a coil or load component whose first two pins resolve to the same
    non-None net id (both terminals on one net — a direct short).
    Check 2: a solved rung whose Boolean expression is the constant TRUE (an
    unconditional rail-to-coil connection with no gating element).
    """
    pin_net = ctx.pin_to_net()
    findings: list[LintFinding] = []
    same_net_flagged: set[int] = set()
    for comp in ctx.components:
        if comp.type_code not in COIL_AND_LOAD_CODES:
            continue
        pin_names = [name for _dx, _dy, name in component_pins(comp)]
        if len(pin_names) < 2:
            continue
        nids = [pin_net.get((comp.idx, name)) for name in pin_names[:2]]
        if nids[0] is None or nids[0] != nids[1]:
            continue
        name = comp.label or comp.type_code
        kind = comp.description or comp.type_code
        findings.append(
            _finding(
                "shorted_coil",
                "error",
                f"{name} ({kind}) has both terminals on the same net {nids[0]} (direct short)",
                detail=f"{name}|same_net|{nids[0]}",
                idx=comp.idx,
            )
        )
        same_net_flagged.add(comp.idx)
    for eq in ctx.equations:
        if not eq.solved or eq.expression.strip().upper() != "TRUE":
            continue
        if eq.coil_idx in same_net_flagged:
            continue  # already reported by the same-net check
        findings.append(
            _finding(
                "shorted_coil",
                "error",
                f"coil {eq.coil_label} is driven unconditionally "
                "(rung resolves to TRUE: rail-to-coil short)",
                detail=f"{eq.coil_label}|unconditional_TRUE",
                idx=eq.coil_idx,
            )
        )
    return findings


def rail_without_load(ctx: LintContext) -> list[LintFinding]:
    """Power rails feeding no load.

    A rail carries a load when any net attached to its pins also carries a pin
    of a component that is neither a rail nor a PLC-module power-supply
    terminal. Rails wired only to the PLC supply terminals (or to nothing at
    all) are reported once per rail component.
    """
    pin_net = ctx.pin_to_net()
    nets = ctx.net_by_id()
    findings: list[LintFinding] = []
    for comp in ctx.components:
        if comp.type_code not in RAIL_CODES:
            continue
        attached: set[int] = set()
        for _dx, _dy, pin_name in component_pins(comp):
            nid = pin_net.get((comp.idx, pin_name))
            if nid is not None:
                attached.add(nid)
        load_pins = 0
        for nid in attached:
            for p in nets[nid].pins:
                if int(p["idx"]) == comp.idx:
                    continue
                type_code = str(p["type_code"])
                if type_code in RAIL_CODES:
                    continue
                if type_code in PLC_CODES and str(p["pin"]) in PLC_POWER_PIN_NAMES:
                    continue
                load_pins += 1
        if load_pins:
            continue
        name = comp.label or comp.type_code
        findings.append(
            _finding(
                "rail_without_load",
                "info",
                f"{comp.description} {name} carries no load "
                "(no field device, coil, contact, or I/O circuit connected)",
                detail=f"{name}|{comp.type_code}",
                idx=comp.idx,
            )
        )
    return findings


def duplicate_label(ctx: LintContext) -> list[LintFinding]:
    """Two or more uniquely-tagged components sharing the same tag.

    Contacts, coils (S/R pairs are legal; '=' coils are covered by
    ``duplicate_normal_coil``), rails (``-X``), and FBD gates (``-U``) are
    intentionally excluded — only components whose tags must be unique
    (field devices, timers, PLC modules, cylinders, motors) are grouped.
    """
    by_tag: dict[str, list[CadComponent]] = {}
    for comp in ctx.components:
        if comp.type_code not in UNIQUE_TAG_CODES:
            continue
        tag = comp.label.strip().lower()
        if not tag:
            continue
        by_tag.setdefault(tag, []).append(comp)
    findings: list[LintFinding] = []
    for _tag, comps in sorted(by_tag.items()):
        if len(comps) < 2:
            continue
        comps_sorted = sorted(comps, key=lambda c: c.idx)
        first = comps_sorted[0]
        kind = first.description or first.type_code
        findings.append(
            _finding(
                "duplicate_label",
                "warning",
                f"{len(comps_sorted)} components share the unique tag {first.label} ({kind})",
                detail=f"{first.label}|{len(comps_sorted)}",
                idx=first.idx,
            )
        )
    return findings


def address_collision(ctx: LintContext) -> list[LintFinding]:
    """PLC address collisions: shared terminal nets, duplicate terminal claims,
    and coils illegally driving input terminals."""
    findings: list[LintFinding] = []
    seen: set[tuple[str, str]] = set()

    # Check 1: multiple field devices wired to one PLC I/O terminal net
    for net in ctx.nets:
        plc_io_pins = [
            p
            for p in net.pins
            if str(p["type_code"]) in PLC_CODES and str(p["pin"]).startswith(("I", "Q"))
        ]
        if not plc_io_pins:
            continue
        devices = {int(p["idx"]) for p in net.pins if str(p["type_code"]) in FIELD_DEVICE_CODES}
        if len(devices) < 2:
            continue
        plc_pin = plc_io_pins[0]
        key = ("shared_net", f"{plc_pin['idx']}|{plc_pin['pin']}")
        if key in seen:
            continue
        seen.add(key)
        plc_name = plc_pin.get("label") or plc_pin["type_code"]
        findings.append(
            _finding(
                "address_collision",
                "error",
                f"{len(devices)} field devices share the {plc_pin['pin']} "
                f"terminal net on {plc_name} (address collision)",
                detail=f"{plc_pin['pin']}|shared_net|{len(devices)}",
                idx=int(plc_pin["idx"]),
            )
        )

    # Check 2: multiple PLC modules claiming the same wired terminal address
    claims: dict[str, dict[int, PlcIoChannel]] = {}
    for ch in ctx.plc_io:
        if not ch.mapped or not ch.terminal:
            continue
        claims.setdefault(ch.terminal.strip().upper(), {})[ch.plc_idx] = ch
    for term, by_plc in sorted(claims.items()):
        if len(by_plc) < 2:
            continue
        first = min(by_plc.values(), key=lambda ch: ch.plc_idx)
        key = ("multi_module", term)
        if key in seen:
            continue
        seen.add(key)
        labels = ", ".join(sorted(ch.plc_label or str(ch.plc_idx) for ch in by_plc.values()))
        findings.append(
            _finding(
                "address_collision",
                "error",
                f"terminal {term} is wired on {len(by_plc)} different PLC modules ({labels})",
                detail=f"{term}|multi_module|{len(by_plc)}",
                idx=first.plc_idx,
            )
        )

    # Check 3: a coil illegally driving a PLC input terminal
    input_terminals = ctx.module_terminal_names("input")
    for coil in ctx.coils():
        tag = coil.label.strip().lower()
        if not tag or tag not in input_terminals:
            continue
        key = ("coil_drives_input", tag)
        if key in seen:
            continue
        seen.add(key)
        findings.append(
            _finding(
                "address_collision",
                "error",
                f"coil {coil.label} drives PLC input terminal {coil.label} "
                "(an input terminal cannot be coil-driven)",
                detail=f"{coil.label}|coil_drives_input",
                idx=coil.idx,
            )
        )
    return findings
