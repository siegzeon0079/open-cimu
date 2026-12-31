"""Logic and tag-related lint rule functions."""

from __future__ import annotations

from open_cimu.lint_context import LintContext
from open_cimu.model import CadComponent, LintFinding


def _finding(
    code: str, severity: str, message: str, detail: str = "", idx: int | None = None
) -> LintFinding:
    return LintFinding(code=code, severity=severity, message=message, detail=detail, idx=idx)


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
            "10050",
            "10051",
            "10060",
            "10061",
            "10062",
            "9003",
            "9008",
            "8012",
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
                (f"solenoid {link.device_label} is shared across cylinders {', '.join(labels)}"),
                detail=f"{link.device_label}|{', '.join(labels)}",
                idx=link.device_idx,
            )
        )
    return findings
