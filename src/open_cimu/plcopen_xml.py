"""PLCopen TC6 0201 XML export sketch for the supported Ladder/FBD subset.

Pure stdlib serializer: imports only ``open_cimu.model``,
``xml.etree.ElementTree``, and ``datetime``. Every emitted XML document parses
cleanly via ``xml.etree.ElementTree.fromstring()`` and escapes all dynamic text
through ElementTree serialization.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import UTC, datetime

from open_cimu.model import ProjectDossier, RungEquation

TC6_NS = "http://www.plcopen.org/xml/tc6_0201"
XHTML_NS = "http://www.w3.org/1999/xhtml"

ET.register_namespace("", TC6_NS)
ET.register_namespace("xhtml", XHTML_NS)

_KEYWORDS = frozenset({"AND", "OR", "NOT", "TRUE", "FALSE", "TON", "IN", "PT", "Q", "ET"})


def _q(tag: str) -> str:
    return f"{{{TC6_NS}}}{tag}"


def _xhtml(tag: str) -> str:
    return f"{{{XHTML_NS}}}{tag}"


def _as_list(dossiers: ProjectDossier | list[ProjectDossier]) -> list[ProjectDossier]:
    return list(dossiers) if isinstance(dossiers, list) else [dossiers]


def _sanitize_ident(raw: str, fallback: str = "Item") -> str:
    """Return a deterministic ASCII IEC-style identifier."""
    out: list[str] = []
    for ch in raw:
        if ch.isascii() and (ch.isalnum() or ch == "_"):
            out.append(ch)
        elif ch in {"-", ".", " ", "/", "\\", ":", "+"} and out and out[-1] != "_":
            out.append("_")
    cleaned = "".join(out).strip("_")
    if not cleaned:
        return fallback
    if cleaned[0].isdigit():
        return f"_{cleaned}"
    return cleaned


def _pou_names(sheets: list[ProjectDossier]) -> list[str]:
    if len(sheets) == 1:
        return ["Main"]
    names: list[str] = []
    seen: dict[str, int] = {}
    for idx, sheet in enumerate(sheets, start=1):
        base = _sanitize_ident(sheet.source, fallback=f"Sheet_{idx}")
        if not base.lower().startswith("sheet"):
            candidate = f"Sheet{idx}_{base}"
        else:
            candidate = base
        count = seen.get(candidate, 0) + 1
        seen[candidate] = count
        names.append(candidate if count == 1 else f"{candidate}_{count}")
    return names


def _scan_expr_symbols(expr: str) -> tuple[set[str], set[str]]:
    """Extract (bool_tags, ton_instances) from a rung Boolean/ST expression."""
    bools: set[str] = set()
    timers: set[str] = set()
    n = len(expr)
    i = 0
    while i < n:
        ch = expr[i]
        # Skip time literals such as T#5s or T#100ms
        if ch in {"T", "t"} and i + 1 < n and expr[i + 1] == "#":
            i += 2
            while i < n and (expr[i].isalnum() or expr[i] in {"_", "."}):
                i += 1
            continue
        if ch.isalpha() or ch == "_":
            start = i
            while i < n and (expr[i].isalnum() or expr[i] in {"_", "."}):
                i += 1
            tok = expr[start:i]
            # Handle TON(<instance>, IN=..., PT=...)
            if tok.upper() == "TON":
                j = i
                while j < n and expr[j].isspace():
                    j += 1
                if j < n and expr[j] == "(":
                    j += 1
                    while j < n and expr[j].isspace():
                        j += 1
                    tstart = j
                    while j < n and (expr[j].isalnum() or expr[j] == "_"):
                        j += 1
                    inst = expr[tstart:j]
                    if inst:
                        timers.add(inst)
                continue
            if tok.upper() not in _KEYWORDS:
                # Skip leading '-' if someone wrote a bare tag; '-' is tokenized before alpha
                bools.add(tok)
            continue
        i += 1
    return bools, timers


def _plc_address(terminal: str, direction: str) -> str:
    """Normalize a PLC terminal (e.g. I1, I0.2, Q1, Q0.0) into IEC %IX/%QX form."""
    t = terminal.strip().upper()
    if not t:
        return ""
    if t.startswith(("%IX", "%QX")):
        return t
    prefix = "%IX" if direction == "input" else "%QX"
    if t[0] in {"I", "Q"} and len(t) > 1:
        rest = t[1:]
        if "." in rest:
            parts = rest.split(".", 1)
            if parts[0].isdigit() and parts[1].isdigit():
                return f"{prefix}{parts[0]}.{parts[1]}"
        elif rest.isdigit():
            idx = int(rest)
            return f"{prefix}0.{idx}"
    return ""


def _collect_vars(dossier: ProjectDossier) -> list[tuple[str, str, str, str]]:
    """Return sorted (name, type_name, address, doc_note) tuples for localVars."""
    var_types: dict[str, str] = {}
    var_addrs: dict[str, str] = {}
    var_notes: dict[str, str] = {}

    for eq in dossier.equations:
        if eq.coil_label and eq.coil_label.upper() not in _KEYWORDS:
            var_types.setdefault(eq.coil_label, "BOOL")
        bools, timers = _scan_expr_symbols(eq.expression)
        for t in timers:
            var_types[t] = "TON"
        for b in bools:
            var_types.setdefault(b, "BOOL")

    for ch in dossier.plc_io:
        term = ch.terminal.strip()
        if not term:
            continue
        var_types.setdefault(term, "BOOL")
        addr = _plc_address(term, ch.direction)
        if addr:
            var_addrs.setdefault(term, addr)
        note_parts = [f"PLC {ch.plc_label or ch.plc_type}".strip(), term]
        if ch.field_device:
            note_parts.append(f"field={ch.field_device}")
        var_notes.setdefault(term, " ".join(note_parts))

    result: list[tuple[str, str, str, str]] = []
    for name in sorted(var_types):
        result.append((name, var_types[name], var_addrs.get(name, ""), var_notes.get(name, "")))
    return result


def _format_st_body(dossier: ProjectDossier, sheet_idx: int, multi: bool) -> str:
    lines: list[str] = []
    if multi:
        lines.append(f"(* Sheet {sheet_idx}: {dossier.source} *)")
    lines.append(f"(* open-cimu rung equations - {dossier.source} *)")
    for rung_idx, eq in enumerate(dossier.equations, start=1):
        lines.append(f"(* Rung {rung_idx}: {eq.coil_label} *)")
        if eq.solved:
            lines.append(eq.st)
        else:
            lines.append(f"(* {eq.coil_label}: rung could not be solved to a +24V rail *)")
    return "\n".join(lines) + "\n"


def _unsolved_rungs(equations: list[RungEquation]) -> list[tuple[int, RungEquation]]:
    return [(i, eq) for i, eq in enumerate(equations, start=1) if not eq.solved]


def export_plcopen_xml(
    dossiers: ProjectDossier | list[ProjectDossier],
    project_name: str = "open_cimu_export",
    *,
    product_version: str = "0.9.0",
) -> str:
    """Export one or more analyzed dossiers as PLCopen TC6 0201 XML."""
    sheets = _as_list(dossiers)
    multi = len(sheets) > 1
    pou_names = _pou_names(sheets)
    timestamp = datetime.now(UTC).replace(microsecond=0).isoformat()

    root = ET.Element(_q("project"))
    ET.SubElement(
        root,
        _q("fileHeader"),
        {
            "companyName": "open-cimu",
            "productName": "open-cimu",
            "productVersion": product_version,
            "creationDateTime": timestamp,
        },
    )

    content_header = ET.SubElement(root, _q("contentHeader"), {"name": project_name})
    coord = ET.SubElement(content_header, _q("coordinateInfo"))
    for lang_tag in ("fbd", "ld", "sfc"):
        lang_el = ET.SubElement(coord, _q(lang_tag))
        ET.SubElement(lang_el, _q("scaling"), {"x": "1", "y": "1"})

    types_el = ET.SubElement(root, _q("types"))
    ET.SubElement(types_el, _q("dataTypes"))
    pous_el = ET.SubElement(types_el, _q("pous"))

    for sidx, (dossier, pou_name) in enumerate(zip(sheets, pou_names, strict=True), start=1):
        pou_el = ET.SubElement(pous_el, _q("pou"), {"name": pou_name, "pouType": "program"})
        iface_el = ET.SubElement(pou_el, _q("interface"))
        local_vars_el = ET.SubElement(iface_el, _q("localVars"))

        for var_name, type_name, addr, note in _collect_vars(dossier):
            attrs: dict[str, str] = {"name": var_name}
            if addr:
                attrs["address"] = addr
            var_el = ET.SubElement(local_vars_el, _q("variable"), attrs)
            type_el = ET.SubElement(var_el, _q("type"))
            if type_name == "BOOL":
                ET.SubElement(type_el, _q("BOOL"))
            else:
                ET.SubElement(type_el, _q("derived"), {"name": type_name})
            if note:
                doc_el = ET.SubElement(var_el, _q("documentation"))
                p_el = ET.SubElement(doc_el, _xhtml("p"))
                p_el.text = note

        body_el = ET.SubElement(pou_el, _q("body"))
        st_el = ET.SubElement(body_el, _q("ST"))
        st_p = ET.SubElement(st_el, _xhtml("p"))
        st_p.text = _format_st_body(dossier, sidx, multi)

        unsolved = _unsolved_rungs(dossier.equations)
        if unsolved:
            doc_el = ET.SubElement(pou_el, _q("documentation"))
            notes = [
                f"Unsolved rung {ridx}: {eq.coil_label or '(unnamed)'} ({eq.coil_type_code})"
                for ridx, eq in unsolved
            ]
            p_el = ET.SubElement(doc_el, _xhtml("p"))
            p_el.text = "; ".join(notes)

    instances_el = ET.SubElement(root, _q("instances"))
    configs_el = ET.SubElement(instances_el, _q("configurations"))
    config_el = ET.SubElement(configs_el, _q("configuration"), {"name": "Config0"})
    res_el = ET.SubElement(config_el, _q("resource"), {"name": "Res0"})
    task_el = ET.SubElement(
        res_el,
        _q("task"),
        {"name": "MainTask", "interval": "T#20ms", "priority": "1"},
    )
    for pou_name in pou_names:
        ET.SubElement(task_el, _q("pouInstance"), {"name": pou_name, "typeName": pou_name})

    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode", xml_declaration=True) + "\n"


__all__ = ["TC6_NS", "XHTML_NS", "export_plcopen_xml"]
