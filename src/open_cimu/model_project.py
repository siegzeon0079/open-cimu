"""Aggregate parsed and analyzed project dossier."""

from __future__ import annotations

from dataclasses import dataclass, field

from open_cimu.model_analysis import (
    BomGroup,
    LabelXref,
    PlcIoChannel,
    PneumaticLink,
    PneumaticSequence,
)
from open_cimu.model_core import (
    CadComponent,
    CadNet,
    CadSheet,
    CadWire,
    LintFinding,
    RungEquation,
)


@dataclass
class ProjectDossier:
    """Full parsed + analyzed project: components, wires, nets, logic, I/O, lint."""

    source: str = ""
    components: list[CadComponent] = field(default_factory=list)
    wires: list[CadWire] = field(default_factory=list)
    nets: list[CadNet] = field(default_factory=list)
    sheet: CadSheet = field(default_factory=CadSheet)
    findings: list[LintFinding] = field(default_factory=list)  # parse/netlist
    record_count: int = 0
    equations: list[RungEquation] = field(default_factory=list)
    plc_io: list[PlcIoChannel] = field(default_factory=list)
    pneumatic_links: list[PneumaticLink] = field(default_factory=list)
    pneumatic_sequence: PneumaticSequence = field(default_factory=PneumaticSequence)
    lint_findings: list[LintFinding] = field(default_factory=list)  # rule engine
    xref: list[LabelXref] = field(default_factory=list)  # label cross-reference
    bom_groups: list[BomGroup] = field(default_factory=list)  # grouped BOM by type_code

    def findings_by_severity(self, severity: str) -> list[LintFinding]:
        return [f for f in self.findings if f.severity == severity]

    def lint_findings_by_severity(self, severity: str) -> list[LintFinding]:
        return [f for f in self.lint_findings if f.severity == severity]

    def summary_counts(self) -> dict[str, object]:
        families: dict[str, int] = {}
        for comp in self.components:
            families[comp.family] = families.get(comp.family, 0) + 1
        return {
            "source": self.source,
            "records": self.record_count,
            "components": len(self.components),
            "wires": sum(1 for w in self.wires if not w.is_junction),
            "junctions": sum(1 for w in self.wires if w.is_junction),
            "nets": len(self.nets),
            "mapped_type_codes": sum(1 for c in self.components if c.mapped),
            "unmapped_type_codes": sum(1 for c in self.components if not c.mapped),
            "plc_modules": sum(1 for c in self.components if c.family == "plc"),
            "pneumatic_cylinders": sum(1 for c in self.components if c.family == "pneumatic"),
            "findings_error": len(self.findings_by_severity("error")),
            "findings_warning": len(self.findings_by_severity("warning")),
            "findings_info": len(self.findings_by_severity("info")),
            "sheet_width": self.sheet.width,
            "sheet_height": self.sheet.height,
            "by_family": families,
            "coils": sum(1 for e in self.equations),
            "coils_solved": sum(1 for e in self.equations if e.solved),
            "plc_inputs": sum(1 for ch in self.plc_io if ch.direction == "input"),
            "plc_inputs_mapped": sum(
                1 for ch in self.plc_io if ch.direction == "input" and ch.mapped
            ),
            "plc_outputs": sum(1 for ch in self.plc_io if ch.direction == "output"),
            "plc_outputs_mapped": sum(
                1 for ch in self.plc_io if ch.direction == "output" and ch.mapped
            ),
            "pneumatic_links": len(self.pneumatic_links),
            "xref_labels": len(self.xref),
            "bom_groups": len(self.bom_groups),
            "lint_error": len(self.lint_findings_by_severity("error")),
            "lint_warning": len(self.lint_findings_by_severity("warning")),
            "lint_info": len(self.lint_findings_by_severity("info")),
        }

    def to_dict(self) -> dict[str, object]:
        return {
            "source": self.source,
            "summary": self.summary_counts(),
            "sheet": self.sheet.to_dict(),
            "components": [c.to_dict() for c in self.components],
            "wires": [w.to_dict() for w in self.wires],
            "nets": [n.to_dict() for n in self.nets],
            "findings": [f.to_dict() for f in self.findings],
            "equations": [e.to_dict() for e in self.equations],
            "plc_io": [ch.to_dict() for ch in self.plc_io],
            "pneumatic_links": [pl.to_dict() for pl in self.pneumatic_links],
            "pneumatic_sequence": self.pneumatic_sequence.to_dict(),
            "lint_findings": [f.to_dict() for f in self.lint_findings],
            "xref": [x.to_dict() for x in self.xref],
            "bom_groups": [g.to_dict() for g in self.bom_groups],
        }


__all__ = ["ProjectDossier"]
