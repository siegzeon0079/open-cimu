"""Analysis result records used by the project dossier."""

from __future__ import annotations

from dataclasses import dataclass, field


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


__all__ = [
    "BomGroup",
    "LabelXref",
    "PlcIoChannel",
    "PneumaticLink",
    "PneumaticSequence",
    "PneumaticStep",
]
