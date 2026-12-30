"""open-cimu: clean-room offline inspector for CADe_SIMU schematic and PLC files."""

from __future__ import annotations

from open_cimu.analysis import analyze_dossier
from open_cimu.model import ProjectDossier

__version__ = "0.9.13"

__all__ = ["ProjectDossier", "__version__", "analyze_dossier"]
