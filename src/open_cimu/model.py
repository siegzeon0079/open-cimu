"""Clean data model for parsed CADe_SIMU projects and analysis results.

One-way data flow: ``parser -> netlist -> analysis -> model -> render/export``.
Every component, wire, pin, and cross-reference is keyed by the sequential
record index (``idx``) — ``rec_id`` is not unique in real files.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class CadComponent:
    """A placed schematic symbol (motor, rail, pushbutton, contact, PLC, cylinder...)."""

    idx: int = 0  # sequential record index (unique; rec_id is NOT)
    rec_id: int = 0
    type_code: str = ""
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
        return (
            self.x + self.bx,
            self.y + self.by,
            self.x + self.bx + self.w,
            self.y + self.by + self.h,
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "idx": self.idx,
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

    idx: int = 0  # sequential record index (unique; rec_id is NOT)
    rec_id: int = 0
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
            "idx": self.idx,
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
    wire_idxs: list[int] = field(default_factory=list)  # keyed by record idx
    pins: list[dict[str, object]] = field(default_factory=list)
    declared_ids: list[int] = field(default_factory=list)
    rail: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "net_id": self.net_id,
            "name": self.name,
            "rail": self.rail,
            "points": [[p[0], p[1]] for p in self.points],
            "wire_idxs": list(self.wire_idxs),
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
    """A parse / netlist / lint diagnostic finding (lint tab + inspect output)."""

    code: str
    severity: str  # "error" | "warning" | "info"
    message: str
    detail: str = ""  # dynamic part (labels, counts) for EN/ES localization
    idx: int | None = None  # sequential record index of the flagged record
    rec_id: int | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "detail": self.detail,
            "idx": self.idx,
            "rec_id": self.rec_id,
        }


@dataclass
class RungEquation:
    """One solved Ladder/FBD rung: a coil and its driving Boolean/ST expression."""

    coil_idx: int = 0  # record idx of the coil (10060 '=' / 10061 'S' / 10062 'R')
    coil_label: str = ""
    coil_kind: str = "="  # "=" | "S" | "R"
    coil_type_code: str = ""
    st: str = ""  # deterministic IEC 61131-3 ST / Boolean statement
    expression: str = ""  # Boolean expression (right-hand side)
    solved: bool = False
    coil_x: float = 0.0
    coil_y: float = 0.0
    elements: list[dict[str, object]] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "coil_idx": self.coil_idx,
            "coil_label": self.coil_label,
            "coil_kind": self.coil_kind,
            "coil_type_code": self.coil_type_code,
            "st": self.st,
            "expression": self.expression,
            "solved": self.solved,
            "coil_x": self.coil_x,
            "coil_y": self.coil_y,
            "elements": list(self.elements),
        }


@dataclass
class PlcIoChannel:
    """One PLC terminal cross-referenced to its field device and logic usage."""

    plc_idx: int = 0  # record idx of the 10202/10203 module
    plc_label: str = ""
    plc_type: str = ""  # "LOGO!" | "S7-1200"
    terminal: str = ""  # "I1" | "I0.2" | "Q1" | "Q0.0" ...
    direction: str = "input"  # "input" | "output"
    field_device: str = ""  # label of the wired field device ("" when none)
    field_device_type: str = ""  # description of the field device
    field_device_idx: int | None = None
    net: str = ""  # net name the terminal is wired to
    logic_usage: str = ""  # human-readable logic cross-reference
    logic_equations: list[str] = field(default_factory=list)  # driving/using ST
    pneumatic: str = ""  # cylinder label(s) the field device acts on/senses
    mapped: bool = False  # True when a field device is wired to the terminal

    def to_dict(self) -> dict[str, object]:
        return {
            "plc_idx": self.plc_idx,
            "plc_label": self.plc_label,
            "plc_type": self.plc_type,
            "terminal": self.terminal,
            "direction": self.direction,
            "field_device": self.field_device,
            "field_device_type": self.field_device_type,
            "field_device_idx": self.field_device_idx,
            "net": self.net,
            "logic_usage": self.logic_usage,
            "logic_equations": list(self.logic_equations),
            "pneumatic": self.pneumatic,
            "mapped": self.mapped,
        }


@dataclass
class PneumaticLink:
    """One pneumatic field device cross-referenced to the cylinder(s) it serves.

    Device-centric: one link per distinct solenoid (9003) or limit switch
    (8012) component matched against cylinder (10500/10501) tag subfields.
    """

    device_idx: int = 0
    device_kind: str = "solenoid"  # "solenoid" | "limit_switch"
    device_label: str = ""
    device_type_code: str = ""
    cylinders: list[dict[str, object]] = field(default_factory=list)
    # each cylinder entry: {"idx", "label", "type_code", "role"}
    # role: "extend" | "retract" | "retracted_sensor" | "extended_sensor"
    plc_terminal: str = ""  # PLC terminal the device is wired to ("" when none)
    logic_usage: str = ""  # coil/equation cross-reference

    def to_dict(self) -> dict[str, object]:
        return {
            "device_idx": self.device_idx,
            "device_kind": self.device_kind,
            "device_label": self.device_label,
            "device_type_code": self.device_type_code,
            "cylinders": list(self.cylinders),
            "plc_terminal": self.plc_terminal,
            "logic_usage": self.logic_usage,
        }


@dataclass
class PneumaticStep:
    """One motion step in a solved pneumatic sequence."""

    step_index: int = 0
    actions: list[str] = field(default_factory=list)
    notation: str = ""
    active_outputs: list[str] = field(default_factory=list)
    active_relays: list[str] = field(default_factory=list)
    limit_states: dict[str, bool] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        return {
            "step_index": self.step_index,
            "actions": list(self.actions),
            "notation": self.notation,
            "active_outputs": list(self.active_outputs),
            "active_relays": list(self.active_relays),
            "limit_states": dict(self.limit_states),
        }


@dataclass
class PneumaticSequence:
    """Extracted pneumatic sequence-of-motion summary for a project."""

    notation: str = ""
    trigger_input: str = ""
    cyclic: bool = False
    cylinders: list[dict[str, object]] = field(default_factory=list)
    steps: list[PneumaticStep] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "notation": self.notation,
            "trigger_input": self.trigger_input,
            "cyclic": self.cyclic,
            "cylinders": [dict(c) for c in self.cylinders],
            "steps": [s.to_dict() for s in self.steps],
        }


@dataclass
class LabelXref:
    """One label cross-reference row: label -> nets -> connected components."""

    label: str = ""  # display label (canonical casing of first occurrence)
    key: str = ""  # normalized (lowercase) grouping key
    component_count: int = 0
    component_indices: list[int] = field(default_factory=list)  # sequential idx
    families: list[str] = field(default_factory=list)  # sorted unique families
    type_codes: list[str] = field(default_factory=list)  # sorted unique codes
    nets: list[str] = field(default_factory=list)  # sorted unique net names
    connected_labels: list[str] = field(default_factory=list)  # sorted other labels
    roles: list[str] = field(default_factory=list)  # sorted summary roles

    def to_dict(self) -> dict[str, object]:
        return {
            "label": self.label,
            "key": self.key,
            "component_count": self.component_count,
            "component_indices": list(self.component_indices),
            "families": list(self.families),
            "type_codes": list(self.type_codes),
            "nets": list(self.nets),
            "connected_labels": list(self.connected_labels),
            "roles": list(self.roles),
        }


@dataclass
class BomGroup:
    """Aggregate BOM row grouped by component ``type_code``."""

    type_code: str = ""
    family: str = "unknown"
    description: str = ""
    count: int = 0
    tags: list[str] = field(default_factory=list)
    unlabeled_count: int = 0

    def to_dict(self) -> dict[str, object]:
        return {
            "type_code": self.type_code,
            "family": self.family,
            "description": self.description,
            "count": self.count,
            "tags": list(self.tags),
            "unlabeled_count": self.unlabeled_count,
        }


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
            "pneumatic_cylinders": sum(
                1 for c in self.components if c.family == "pneumatic"
            ),
            "findings_error": len(self.findings_by_severity("error")),
            "findings_warning": len(self.findings_by_severity("warning")),
            "findings_info": len(self.findings_by_severity("info")),
            "sheet_width": self.sheet.width,
            "sheet_height": self.sheet.height,
            "by_family": families,
            "coils": sum(
                1 for e in self.equations
            ),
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


__all__ = [
    "BomGroup",
    "CadComponent",
    "CadNet",
    "CadSheet",
    "CadWire",
    "LabelXref",
    "LintFinding",
    "PlcIoChannel",
    "PneumaticLink",
    "PneumaticSequence",
    "PneumaticStep",
    "ProjectDossier",
    "RungEquation",
]
