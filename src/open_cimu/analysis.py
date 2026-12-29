"""Analysis pipeline orchestrator (one-way flow: parser -> netlist -> analysis).

Glue only: runs the rung solver, the PLC I/O / pneumatic cross-reference, and
the lint rule engine, attaching their results to the dossier. No parsing,
rendering, or serialization logic lives here.
"""

from __future__ import annotations

from open_cimu.lint import LintContext, run_lint
from open_cimu.logic_solver import solve_rungs
from open_cimu.model import ProjectDossier
from open_cimu.plc_xref import build_xrefs


def analyze_dossier(dossier: ProjectDossier) -> ProjectDossier:
    """Attach equations, PLC I/O channels, pneumatic links, and lint findings."""
    dossier.equations = solve_rungs(dossier.components, dossier.nets)
    dossier.plc_io, dossier.pneumatic_links = build_xrefs(
        dossier.components, dossier.nets, dossier.equations
    )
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
    return dossier


__all__ = ["analyze_dossier"]
