"""Backward-compatible public data model facade."""

from open_cimu.model_analysis import (
    BomGroup,
    LabelXref,
    PlcIoChannel,
    PneumaticLink,
    PneumaticSequence,
    PneumaticStep,
)
from open_cimu.model_core import CadComponent, CadNet, CadSheet, CadWire, LintFinding, RungEquation
from open_cimu.model_project import ProjectDossier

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
