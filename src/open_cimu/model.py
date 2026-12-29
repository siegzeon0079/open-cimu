"""Clean data model for parsed CADe_SIMU projects (components, wires, nets, sheet)."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class CadComponent:
    """A placed schematic symbol (motor, rail, pushbutton, contact, PLC, cylinder...)."""

    rec_id: int
    type_code: str
    label: str = ""
    pin_labels: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    x: float = 0.0
    y: float = 0.0
    x2: float = 0.0
    y2: float = 0.0
    bx: float = 0.0
    by: float = 0.0
    w: float = 0.0
    h: float = 0.0
    net1: int = 0
    net2: int = 0
    tail_extra: str = ""
    family: str = "unknown"
    description: str = ""
    token_count: int = 0
    raw_tokens: list[str] = field(default_factory=list)
    mapped: bool = True
    params: dict[str, str] = field(default_factory=dict)

    def box(self) -> tuple[float, float, float, float]:
        """Absolute bounding box ``(x0, y0, x1, y1)`` of the symbol glyph."""
        return (self.x + self.bx, self.y + self.by, self.x + self.bx + self.w, self.y + self.by + self.h)

    def to_dict(self) -> dict[str, object]:
        return {
            "rec_id": self.rec_id,
            "type_code": self.type_code,
            "label": self.label,
            "family": self.family,
            "description": self.description,
            "mapped": self.mapped,
            "pin_labels": list(self.pin_labels),
            "flags": list(self.flags),
            "x": self.x,
            "y": self.y,
            "x2": self.x2,
            "y2": self.y2,
            "bx": self.bx,
            "by": self.by,
            "w": self.w,
            "h": self.h,
            "net1": self.net1,
            "net2": self.net2,
            "tail_extra": self.tail_extra,
            "token_count": self.token_count,
            "params": dict(self.params),
        }


@dataclass
class CadWire:
    """A wire segment (4000/4009/4018/4019) or junction dot (4001)."""

    rec_id: int
    kind: str = "wire"  # "wire" | "junction"
    x: float = 0.0
    y: float = 0.0
    x2: float = 0.0
    y2: float = 0.0
    net_id: int = 0
    type_code: str = "4018"
    role: str = ""  # "phase" | "neutral" | "signal" | "negative"

    @property
    def is_junction(self) -> bool:
        return self.kind == "junction"

    def to_dict(self) -> dict[str, object]:
        return {
            "rec_id": self.rec_id,
            "kind": self.kind,
            "type_code": self.type_code,
            "role": self.role,
            "x": self.x,
            "y": self.y,
            "x2": self.x2,
            "y2": self.y2,
            "net_id": self.net_id,
        }


@dataclass
class CadNet:
    """One electrically-connected node produced by the union-find extractor."""

    net_id: int = 0
    name: str = ""
    points: list[tuple[float, float]] = field(default_factory=list)
    wire_ids: list[int] = field(default_factory=list)
    pins: list[dict[str, object]] = field(default_factory=list)
    declared_ids: list[int] = field(default_factory=list)
    rail: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "net_id": self.net_id,
            "name": self.name,
            "rail": self.rail,
            "points": [[p[0], p[1]] for p in self.points],
            "wire_ids": list(self.wire_ids),
            "pins": list(self.pins),
            "declared_ids": list(self.declared_ids),
        }


@dataclass
class CadSheet:
    """Trailer sheet metadata (size in drawing units + raw meta tokens)."""

    width: float = 0.0
    height: float = 0.0
    meta: list[str] = field(default_factory=list)
    titleblock: dict[str, str] = field(default_factory=dict)
    raw_title_fields: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "width": self.width,
            "height": self.height,
            "meta": list(self.meta),
            "titleblock": dict(self.titleblock),
        }


@dataclass
class LintFinding:
    """A parse / netlist diagnostic finding (lint tab + inspect output)."""

    code: str
    severity: str  # "error" | "warning" | "info"
    message: str
    rec_id: int | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "rec_id": self.rec_id,
        }


@dataclass
class ProjectDossier:
    """Full parsed project: components, wires, union-find nets, sheet, findings."""

    source: str = ""
    components: list[CadComponent] = field(default_factory=list)
    wires: list[CadWire] = field(default_factory=list)
    nets: list[CadNet] = field(default_factory=list)
    sheet: CadSheet = field(default_factory=CadSheet)
    findings: list[LintFinding] = field(default_factory=list)
    record_count: int = 0

    def findings_by_severity(self, severity: str) -> list[LintFinding]:
        return [f for f in self.findings if f.severity == severity]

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
            "pneumatic_cylinders": sum(
                1 for c in self.components if c.family == "pneumatic"
            ),
            "findings_error": len(self.findings_by_severity("error")),
            "findings_warning": len(self.findings_by_severity("warning")),
            "findings_info": len(self.findings_by_severity("info")),
            "sheet_width": self.sheet.width,
            "sheet_height": self.sheet.height,
            "by_family": families,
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
        }


__all__ = [
    "CadComponent",
    "CadNet",
    "CadSheet",
    "CadWire",
    "LintFinding",
    "ProjectDossier",
]
