"""Declarative rule-based lint engine.

Pure module (one-way flow: ``parser -> netlist -> analysis -> lint``): one
small independent function per rule, registered in ``LINT_RULES`` so future
3-phase/motor/safety rules append cleanly without touching the engine or the
renderers. Findings are keyed by sequential record index (``idx``).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from open_cimu.model import (
    CadComponent,
    CadNet,
    CadWire,
    LintFinding,
    PlcIoChannel,
    PneumaticLink,
    RungEquation,
)
from open_cimu.netlist import PLC_CODES, component_pins

# Structural rule code sets (verified type-code catalog families).
RAIL_CODES = frozenset({
    "3000", "3001", "3002", "3003", "3004", "3005", "3007",
    "3008", "3009", "3010", "3011", "3012", "3013", "3014",
})
COIL_AND_LOAD_CODES = frozenset({"10060", "10061", "10062", "9003", "9008", "1002"})
FIELD_DEVICE_CODES = frozenset({"8000", "8004", "8008", "8012", "9003", "9008", "1002"})
UNIQUE_TAG_CODES = frozenset(
    {"1002", "8000", "8004", "8008", "8012", "9003", "9008", "10066", "10202",
     "10203", "10500", "10501"}
)


@dataclass
class LintContext:
    """Everything the rules may inspect — no renderer or CLI access."""

    components: list[CadComponent] = field(default_factory=list)
    wires: list[CadWire] = field(default_factory=list)
    nets: list[CadNet] = field(default_factory=list)
    equations: list[RungEquation] = field(default_factory=list)
    plc_io: list[PlcIoChannel] = field(default_factory=list)
    pneumatic_links: list[PneumaticLink] = field(default_factory=list)

    # -- shared derived lookups (computed once, read-only for rules) --------
    def contacts(self) -> list[CadComponent]:
        return [c for c in self.components if c.type_code in ("10050", "10051")]

    def coils(self) -> list[CadComponent]:
        return [c for c in self.components if c.type_code in ("10060", "10061", "10062")]

    def used_contact_labels(self) -> set[str]:
        """Normalized labels of contacts referenced by any solved equation."""
        used: set[str] = set()
        for eq in self.equations:
            for el in eq.elements:
                if el["role"] in ("contact", "field_input") and el["label"]:
                    used.add(str(el["label"]).strip().lower())
        return used

    def driven_output_labels(self) -> set[str]:
        """Normalized labels of output tags driven by coils or gate nets."""
        driven = {eq.coil_label.strip().lower() for eq in self.equations if eq.solved}
        for ch in self.plc_io:
            if (
                ch.direction == "output"
                and ch.logic_usage.startswith("driven")
                and ch.terminal
            ):
                driven.add(ch.terminal.strip().lower())
        return driven

    def plc_input_terminals(self) -> set[str]:
        """Wired input terminal names (normalized) across all PLC modules."""
        return {
            ch.terminal.strip().lower()
            for ch in self.plc_io
            if ch.direction == "input"
        }

    def plc_output_terminals(self) -> set[str]:
        """Wired output terminal names (normalized) across all PLC modules."""
        return {
            ch.terminal.strip().lower()
            for ch in self.plc_io
            if ch.direction == "output"
        }

    def module_terminal_names(self, direction: str) -> set[str]:
        """ALL terminal names of the present PLC modules (wired or not)."""
        names: set[str] = set()
        for comp in self.components:
            if comp.type_code not in PLC_CODES:
                continue
            for _dx, _dy, name in component_pins(comp):
                if direction == "input" and name.startswith("I") or direction == "output" and name.startswith("Q"):
                    names.add(name.lower())
        return names

    def net_by_id(self) -> dict[int, CadNet]:
        """0-based net index -> CadNet.

        The net list index is the authoritative net id used by the structural
        rules: it is 0-indexed, so ``0`` is a VALID net id — never test
        ``if not nid`` on these ids.
        """
        return dict(enumerate(self.nets))

    def pin_to_net(self) -> dict[tuple[int, str], int]:
        """``(component idx, pin name) -> 0-based net index`` for every wired pin.

        Unwired pins (not attached to any net) are simply absent from the map;
        ``0`` is a valid mapped value (first net in the list).
        """
        out: dict[tuple[int, str], int] = {}
        for ni, net in enumerate(self.nets):
            for p in net.pins:
                out.setdefault((int(p["idx"]), str(p["pin"])), ni)
        return out


LintRuleFn = Callable[[LintContext], list[LintFinding]]


def _finding(
    code: str, severity: str, message: str, detail: str = "", idx: int | None = None
) -> LintFinding:
    return LintFinding(
        code=code, severity=severity, message=message, detail=detail, idx=idx
    )


# ---------------------------------------------------------------------------
# Rules (one small independent function each)
# ---------------------------------------------------------------------------

def wired_input_unused_in_logic(ctx: LintContext) -> list[LintFinding]:
    """Wired PLC input terminals whose tag no Ladder/FBD contact ever uses."""
    used = ctx.used_contact_labels()
    findings: list[LintFinding] = []
    for ch in ctx.plc_io:
        if ch.direction != "input" or not ch.mapped:
            continue
        if ch.terminal.strip().lower() in used:
            continue
        findings.append(
            _finding(
                "wired_input_unused_in_logic",
                "warning",
                (
                    f"wired input {ch.terminal} ({ch.field_device} on {ch.plc_label}) "
                    "is never used in Ladder/FBD logic"
                ),
                detail=f"{ch.terminal}|{ch.field_device}|{ch.plc_label}",
                idx=ch.plc_idx,
            )
        )
    return findings


def wired_output_undriven_in_logic(ctx: LintContext) -> list[LintFinding]:
    """Wired PLC output terminals no coil or gate drives."""
    driven = ctx.driven_output_labels()
    findings: list[LintFinding] = []
    for ch in ctx.plc_io:
        if ch.direction != "output" or not ch.mapped:
            continue
        if ch.terminal.strip().lower() in driven:
            continue
        findings.append(
            _finding(
                "wired_output_undriven_in_logic",
                "warning",
                (
                    f"wired output {ch.terminal} ({ch.field_device} on {ch.plc_label}) "
                    "is not driven by any Ladder/FBD coil or gate"
                ),
                detail=f"{ch.terminal}|{ch.field_device}|{ch.plc_label}",
                idx=ch.plc_idx,
            )
        )
    return findings


def logic_input_unwired_on_plc(ctx: LintContext) -> list[LintFinding]:
    """Contacts referencing a PLC input terminal that is not wired on the module."""
    wired = ctx.plc_input_terminals()
    module_terminals = ctx.module_terminal_names("input")
    findings: list[LintFinding] = []
    fired: set[str] = set()
    for contact in ctx.contacts():
        tag = contact.label.strip().lower()
        # Fire only when the tag names an existing-but-unwired terminal of a
        # present module; plain relay tags (no terminal match) never fire, so
        # relay-only schematics cannot produce false positives.
        if not tag or tag not in module_terminals or tag in wired or tag in fired:
            continue
        fired.add(tag)
        findings.append(
            _finding(
                "logic_input_unwired_on_plc",
                "warning",
                (
                    f"contact {contact.label} references input {contact.label} "
                    "which is not wired on the PLC module"
                ),
                detail=f"{contact.label}",
                idx=contact.idx,
            )
        )
    return findings


def logic_output_unwired_on_plc(ctx: LintContext) -> list[LintFinding]:
    """Coils referencing a PLC output terminal that is not wired on the module."""
    wired = ctx.plc_output_terminals()
    module_terminals = ctx.module_terminal_names("output")
    findings: list[LintFinding] = []
    fired: set[str] = set()
    for coil in ctx.coils():
        tag = coil.label.strip().lower()
        if not tag or tag not in module_terminals or tag in wired or tag in fired:
            continue
        fired.add(tag)
        findings.append(
            _finding(
                "logic_output_unwired_on_plc",
                "warning",
                (
                    f"coil {coil.label} drives output {coil.label} "
                    "which is not wired on the PLC module"
                ),
                detail=f"{coil.label}",
                idx=coil.idx,
            )
        )
    return findings


def duplicate_normal_coil(ctx: LintContext) -> list[LintFinding]:
    """Two or more normal ('=') coils sharing the same tag (double-wind risk)."""
    by_tag: dict[str, list[CadComponent]] = {}
    for coil in ctx.coils():
        if coil.type_code != "10060":
            continue
        tag = coil.label.strip().lower()
        if tag:
            by_tag.setdefault(tag, []).append(coil)
    findings: list[LintFinding] = []
    for tag, coils in sorted(by_tag.items()):
        if len(coils) < 2:
            continue
        coils_sorted = sorted(coils, key=lambda c: c.idx)
        findings.append(
            _finding(
                "duplicate_normal_coil",
                "warning",
                (
                    f"{len(coils)} normal '=' coils share tag {coils_sorted[0].label} "
                    "(last one wins; use S/R coils for latching)"
                ),
                detail=f"{coils_sorted[0].label}|{len(coils)}",
                idx=coils_sorted[0].idx,
            )
        )
    return findings


def case_mismatch_tags(ctx: LintContext) -> list[LintFinding]:
    """The same tag appears with different letter cases across components."""
    forms: dict[str, set[str]] = {}
    for comp in ctx.components:
        if comp.type_code not in (
            "10050", "10051", "10060", "10061", "10062", "9003", "9008", "8012"
        ):
            continue
        label = comp.label.strip()
        if not label:
            continue
        forms.setdefault(label.lower(), set()).add(label)
    findings: list[LintFinding] = []
    for tag, variants in sorted(forms.items()):
        if len(variants) < 2:
            continue
        ordered = sorted(variants)
        findings.append(
            _finding(
                "case_mismatch_tags",
                "warning",
                f"tag '{ordered[0]}' also appears as {ordered[1:]} (case mismatch)",
                detail=f"{ordered[0]}|{'|'.join(ordered[1:])}",
            )
        )
    return findings


def solenoid_shared_across_cylinders(ctx: LintContext) -> list[LintFinding]:
    """One solenoid valve coil driving two or more different cylinders."""
    findings: list[LintFinding] = []
    for link in ctx.pneumatic_links:
        if link.device_kind != "solenoid":
            continue
        cylinders = {int(c["idx"]) for c in link.cylinders}
        if len(cylinders) < 2:
            continue
        labels = sorted({str(c["label"]) for c in link.cylinders})
        findings.append(
            _finding(
                "solenoid_shared_across_cylinders",
                "info",
                (
                    f"solenoid {link.device_label} is shared across cylinders "
                    f"{', '.join(labels)}"
                ),
                detail=f"{link.device_label}|{', '.join(labels)}",
                idx=link.device_idx,
            )
        )
    return findings


FLOATING_PIN_SKIP_FAMILIES = frozenset({"graphic", "annotation", "marker", "grafcet", "terminal"})
FLOATING_PIN_SKIP_CODES = frozenset({"20000", "1", "2", "6", "8", "8023"})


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
                f"{name} ({kind}) has both terminals on the same net "
                f"{nids[0]} (direct short)",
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


# PLC module power-supply terminal pins (P1/P2 on LOGO!, L1/N/PE/L+/M/1M/1L on
# S7-1200). A rail feeding ONLY these (or nothing at all) carries no load: the
# module feed is a supply connection, not a load. PLC I/O terminals (I*/Q*)
# DO count as load connections (relay / signal circuits).
PLC_POWER_PIN_NAMES = frozenset({"P1", "P2", "L1", "N", "PE", "L+", "M", "1M", "1L"})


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
                f"{len(comps_sorted)} components share the unique tag "
                f"{first.label} ({kind})",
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
            if str(p["type_code"]) in PLC_CODES
            and str(p["pin"]).startswith(("I", "Q"))
        ]
        if not plc_io_pins:
            continue
        devices = {
            int(p["idx"]) for p in net.pins if str(p["type_code"]) in FIELD_DEVICE_CODES
        }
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
                f"terminal {term} is wired on {len(by_plc)} different PLC "
                f"modules ({labels})",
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


__all__ = [
    "LINT_RULES",
    "LintContext",
    "LintRuleFn",
    "run_lint",
]
