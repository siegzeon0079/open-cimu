"""Analysis pipeline orchestrator (one-way flow: parser -> netlist -> analysis).

Glue only: runs the rung solver, the PLC I/O / pneumatic cross-reference, and
the lint rule engine, attaching their results to the dossier. No parsing,
rendering, or serialization logic lives here.
"""

from __future__ import annotations

from open_cimu.bom import build_bom_groups
from open_cimu.detector import CadStream
from open_cimu.label_xref import build_label_xref
from open_cimu.lint import LintContext, run_lint
from open_cimu.logic_solver import solve_rungs
from open_cimu.model import ProjectDossier
from open_cimu.netlist import prefix_net_names
from open_cimu.parser_cad import parse_stream
from open_cimu.plc_xref import build_xrefs
from open_cimu.pneumatic_seq import extract_pneumatic_sequence


def analyze_dossier(dossier: ProjectDossier) -> ProjectDossier:
    """Attach equations, PLC I/O channels, pneumatic links, lint, and xref."""
    dossier.equations = solve_rungs(dossier.components, dossier.nets)
    dossier.plc_io, dossier.pneumatic_links = build_xrefs(
        dossier.components, dossier.nets, dossier.equations
    )
    dossier.pneumatic_sequence = extract_pneumatic_sequence(dossier)
    dossier.lint_findings = run_lint(
        LintContext(
            components=dossier.components,
            wires=dossier.wires,
            nets=dossier.nets,
            equations=dossier.equations,
            plc_io=dossier.plc_io,
            pneumatic_links=dossier.pneumatic_links,
        )
    )
    dossier.xref = build_label_xref(dossier)
    dossier.bom_groups = build_bom_groups(dossier)
    return dossier


def analyze_streams(streams: list[CadStream]) -> list[ProjectDossier]:
    """Parse + analyze every detected stream as one multi-sheet project.

    Sheets are parsed in the detector's deterministic order, then analyzed
    independently. For multi-sheet projects the net names are prefixed
    ``S<idx>:`` BEFORE analysis so PLC I/O channel net references stay
    consistent (rung solving uses ``net.rail``, which is not prefixed).
    """
    dossiers = [parse_stream(s.display_name, s.data) for s in streams]
    prefix_net_names(dossiers)
    return [analyze_dossier(d) for d in dossiers]


__all__ = ["analyze_dossier", "analyze_streams"]
