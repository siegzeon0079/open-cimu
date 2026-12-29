"""Centralized export serialization (JSON / CSV / ST) shared by CLI and HTML.

One export layer for every artifact: ``cli.py`` and ``render_html.py`` both
consume these functions, and all CSV cells pass through ``csv_safe_cell()``
(OWASP formula-injection neutralization).

Multi-sheet dossiers (several CADe_SIMU streams in one ``.zip``) add a
``sheet`` column to BOM and PLC I/O CSVs and ``(* Sheet N: <name> *)``
section headers to ST listings; single-sheet schemas stay byte-compatible.
"""

from __future__ import annotations

import csv
import io
import json

from open_cimu.model import ProjectDossier
from open_cimu.plcopen_xml import export_plcopen_xml

BOM_CSV_HEADER = (
    "rec_id", "type_code", "label", "family", "description",
    "x", "y", "net1", "net2",
)
BOM_GROUPED_CSV_HEADER = (
    "type_code", "family", "description", "count", "unlabeled_count", "tags",
)
PLC_IO_CSV_HEADER = (
    "plc", "terminal", "direction", "field_device", "field_device_type",
    "net", "pneumatic", "logic_usage", "mapped",
)
XREF_CSV_HEADER = (
    "label", "component_count", "families", "type_codes", "nets", "connected_labels",
)


def _as_list(dossiers: ProjectDossier | list[ProjectDossier]) -> list[ProjectDossier]:
    return list(dossiers) if isinstance(dossiers, list) else [dossiers]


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


def export_bundle_json(dossiers: ProjectDossier | list[ProjectDossier], source_name: str = "") -> str:
    """JSON for a whole (possibly multi-sheet) project.

    Single-sheet projects keep the single dossier object; multi-sheet
    projects emit ``{"source": ..., "sheets": [...]}`` so no sheet is dropped.
    """
    sheets = _as_list(dossiers)
    if len(sheets) == 1:
        return export_json(sheets[0])
    return json.dumps(
        {"source": source_name, "sheets": [d.to_dict() for d in sheets]},
        indent=2,
        ensure_ascii=False,
    )


def export_csv(dossiers: ProjectDossier | list[ProjectDossier]) -> str:
    """BOM rows as CSV; a ``sheet`` column is added for multi-sheet projects."""
    sheets = _as_list(dossiers)
    multi = len(sheets) > 1
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(("sheet", *BOM_CSV_HEADER) if multi else BOM_CSV_HEADER)
    for dossier in sheets:
        for c in dossier.components:
            row = [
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
            if multi:
                row.insert(0, csv_safe_cell(dossier.source))
            writer.writerow(row)
    return out.getvalue()


def export_bom_grouped_csv(dossiers: ProjectDossier | list[ProjectDossier]) -> str:
    """Grouped BOM by type code as CSV; adds ``sheet`` column when multi-sheet."""
    sheets = _as_list(dossiers)
    multi = len(sheets) > 1
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(("sheet", *BOM_GROUPED_CSV_HEADER) if multi else BOM_GROUPED_CSV_HEADER)
    for dossier in sheets:
        for group in dossier.bom_groups:
            row = [
                csv_safe_cell(group.type_code),
                csv_safe_cell(group.family),
                csv_safe_cell(group.description),
                csv_safe_cell(group.count),
                csv_safe_cell(group.unlabeled_count),
                csv_safe_cell("; ".join(group.tags)),
            ]
            if multi:
                row.insert(0, csv_safe_cell(dossier.source))
            writer.writerow(row)
    return out.getvalue()


def export_plc_io_csv(dossiers: ProjectDossier | list[ProjectDossier]) -> str:
    """PLC I/O cross-reference as CSV; a ``sheet`` column for multi-sheet projects."""
    sheets = _as_list(dossiers)
    multi = len(sheets) > 1
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(("sheet", *PLC_IO_CSV_HEADER) if multi else PLC_IO_CSV_HEADER)
    for dossier in sheets:
        for ch in dossier.plc_io:
            row = [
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
            if multi:
                row.insert(0, csv_safe_cell(dossier.source))
            writer.writerow(row)
    return out.getvalue()


def export_xref_csv(dossiers: ProjectDossier | list[ProjectDossier]) -> str:
    """Label cross-reference as CSV; a ``sheet`` column for multi-sheet projects.

    List columns (families, type_codes, nets, connected_labels) are joined
    with ``"; "`` and every cell passes through ``csv_safe_cell()``.
    """
    sheets = _as_list(dossiers)
    multi = len(sheets) > 1
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(("sheet", *XREF_CSV_HEADER) if multi else XREF_CSV_HEADER)
    for dossier in sheets:
        for row in dossier.xref:
            cells = [
                csv_safe_cell(row.label),
                csv_safe_cell(row.component_count),
                csv_safe_cell("; ".join(row.families)),
                csv_safe_cell("; ".join(row.type_codes)),
                csv_safe_cell("; ".join(row.nets)),
                csv_safe_cell("; ".join(row.connected_labels)),
            ]
            if multi:
                cells.insert(0, csv_safe_cell(dossier.source))
            writer.writerow(cells)
    return out.getvalue()


def export_st(dossiers: ProjectDossier | list[ProjectDossier]) -> str:
    """Solved rung equations as an IEC 61131-3 ST / Boolean listing.

    Multi-sheet projects get a clear ``(* Sheet N: <name> *)`` header per
    sheet; single-sheet output stays byte-compatible with earlier releases.
    """
    sheets = _as_list(dossiers)
    multi = len(sheets) > 1
    lines: list[str] = []
    for sidx, dossier in enumerate(sheets, start=1):
        if multi:
            lines.append(f"(* Sheet {sidx}: {dossier.source} *)")
        lines.append(f"(* open-cimu rung equations - {dossier.source} *)")
        for eq in dossier.equations:
            if eq.solved:
                lines.append(eq.st)
            else:
                lines.append(f"(* {eq.coil_label}: rung could not be solved to a +24V rail *)")
    return "\n".join(lines) + "\n"


SEQUENCE_CSV_HEADER = [
    "step_index",
    "notation",
    "actions",
    "active_outputs",
    "active_relays",
    "limit_states",
]


def export_sequence_csv(dossiers: ProjectDossier | list[ProjectDossier]) -> str:
    """Export the pneumatic sequence-of-motion table as formula-safe CSV."""
    items = dossiers if isinstance(dossiers, list) else [dossiers]
    multi = len(items) > 1
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    header = (["sheet"] + SEQUENCE_CSV_HEADER) if multi else SEQUENCE_CSV_HEADER
    writer.writerow(header)
    for dossier in items:
        for step in dossier.pneumatic_sequence.steps:
            limits = "; ".join(f"{k}={'1' if v else '0'}" for k, v in sorted(step.limit_states.items()))
            row = [
                csv_safe_cell(step.step_index),
                csv_safe_cell(step.notation),
                csv_safe_cell(", ".join(step.actions)),
                csv_safe_cell(", ".join(step.active_outputs)),
                csv_safe_cell(", ".join(step.active_relays)),
                csv_safe_cell(limits),
            ]
            if multi:
                row.insert(0, csv_safe_cell(dossier.source))
            writer.writerow(row)
    return buf.getvalue()


__all__ = [
    "BOM_CSV_HEADER",
    "BOM_GROUPED_CSV_HEADER",
    "PLC_IO_CSV_HEADER",
    "SEQUENCE_CSV_HEADER",
    "XREF_CSV_HEADER",
    "csv_safe_cell",
    "export_bom_grouped_csv",
    "export_bundle_json",
    "export_csv",
    "export_json",
    "export_plc_io_csv",
    "export_plcopen_xml",
    "export_sequence_csv",
    "export_st",
    "export_xref_csv",
]
