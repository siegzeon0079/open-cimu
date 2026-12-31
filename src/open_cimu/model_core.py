"""Core parsed CADe_SIMU data records."""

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


__all__ = ["CadComponent", "CadNet", "CadSheet", "CadWire", "LintFinding", "RungEquation"]
