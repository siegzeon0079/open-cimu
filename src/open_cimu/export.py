"""Centralized export serialization (JSON / CSV / ST) shared by CLI and HTML.

One export layer for every artifact: ``cli.py`` and ``render_html.py`` both
consume these functions, and all CSV cells pass through ``csv_safe_cell()``
(OWASP formula-injection neutralization).
"""

from __future__ import annotations

import csv
import io
import json

from open_cimu.model import ProjectDossier

BOM_CSV_HEADER = (
    "rec_id", "type_code", "label", "family", "description",
    "x", "y", "net1", "net2",
)
PLC_IO_CSV_HEADER = (
    "plc", "terminal", "direction", "field_device", "field_device_type",
    "net", "pneumatic", "logic_usage", "mapped",
)


def csv_safe_cell(value: object) -> str:
    """Neutralize CSV formula injection in a cell value (OWASP rule).

    Prefixes values that start with ``=``, ``+``, ``-``, ``@``, tab or CR with
    an apostrophe and strips structurally dangerous control characters
    (newlines and other C0 codes; tab and CR are preserved inside the quoted
    cell so no data is lost).
    """
    text = "" if value is None else str(value)
    dangerous = text[:1] in {"=", "+", "-", "@", "\t", "\r"}
    text = "".join(ch for ch in text if ch >= " " or ch in "\t\r")
    if dangerous:
        return "'" + text
    return text


def export_json(dossier: ProjectDossier) -> str:
    """Full project dossier as pretty JSON (includes equations, plc_io, lint)."""
    return json.dumps(dossier.to_dict(), indent=2, ensure_ascii=False)


def export_csv(dossier: ProjectDossier) -> str:
    """BOM rows as CSV with formula-neutralized cells."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(BOM_CSV_HEADER)
    for c in dossier.components:
        writer.writerow(
            [
                csv_safe_cell(c.rec_id),
                csv_safe_cell(c.type_code),
                csv_safe_cell(c.label),
                csv_safe_cell(c.family),
                csv_safe_cell(c.description),
                csv_safe_cell(c.x),
                csv_safe_cell(c.y),
                csv_safe_cell(c.net1),
                csv_safe_cell(c.net2),
            ]
        )
    return out.getvalue()


def export_plc_io_csv(dossier: ProjectDossier) -> str:
    """PLC I/O cross-reference table as CSV with formula-neutralized cells."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(PLC_IO_CSV_HEADER)
    for ch in dossier.plc_io:
        writer.writerow(
            [
                csv_safe_cell(ch.plc_label),
                csv_safe_cell(ch.terminal),
                csv_safe_cell(ch.direction),
                csv_safe_cell(ch.field_device),
                csv_safe_cell(ch.field_device_type),
                csv_safe_cell(ch.net),
                csv_safe_cell(ch.pneumatic),
                csv_safe_cell(ch.logic_usage),
                csv_safe_cell("yes" if ch.mapped else "no"),
            ]
        )
    return out.getvalue()


def export_st(dossier: ProjectDossier) -> str:
    """Solved rung equations as an IEC 61131-3 ST / Boolean listing."""
    lines = [f"(* open-cimu rung equations - {dossier.source} *)"]
    for eq in dossier.equations:
        if eq.solved:
            lines.append(eq.st)
        else:
            lines.append(f"(* {eq.coil_label}: rung could not be solved to a +24V rail *)")
    return "\n".join(lines) + "\n"


__all__ = [
    "BOM_CSV_HEADER",
    "PLC_IO_CSV_HEADER",
    "csv_safe_cell",
    "export_csv",
    "export_json",
    "export_plc_io_csv",
    "export_st",
]
