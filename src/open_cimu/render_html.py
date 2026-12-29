"""Standalone ISA-101.01 HTML dossier renderer with EN/ES + Dark/Light toggles.

The dossier is a single self-contained ``.html`` file: inline CSS (ISA-101
tokens), inline JS (tab navigation, theme/language persistence, CSV/JSON
export with formula neutralization), a restrictive CSP meta header, and the
parsed project payload embedded as JSON. Zero external resources.
"""

from __future__ import annotations

import csv
import html as html_mod
import io
import json

from open_cimu.model import ProjectDossier
from open_cimu.render_svg import render_sheet_svg

CSP_META = (
    '<meta http-equiv="Content-Security-Policy" '
    "content=\"default-src 'none'; style-src 'unsafe-inline'; "
    "script-src 'unsafe-inline'; img-src data:;\">"
)

_TABS = [
    ("schematics", "Schematics", "Esquemas"),
    ("components", "Components (BOM)", "Componentes (BOM)"),
    ("netlist", "Netlist / Wires", "Netlist / Cables"),
    ("plcio", "PLC I/O", "E/S del PLC"),
    ("lint", "Lint", "Diagnostico"),
    ("export", "Export", "Exportar"),
]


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


def export_csv(dossier: ProjectDossier) -> str:
    """BOM rows as CSV with formula-neutralized cells."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["rec_id", "type_code", "label", "family", "description", "x", "y", "net1", "net2"])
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


def export_json(dossier: ProjectDossier) -> str:
    return json.dumps(dossier.to_dict(), indent=2, ensure_ascii=False)


def _payload(dossiers: list[ProjectDossier], source_name: str) -> str:
    data = {
        "source": source_name,
        "version": "0.1.0",
        "sheets": [
            {
                "name": d.source,
                "summary": d.summary_counts(),
                "sheet": d.sheet.to_dict(),
                "components": [c.to_dict() for c in d.components],
                "wires": [w.to_dict() for w in d.wires],
                "nets": [n.to_dict() for n in d.nets],
                "findings": [f.to_dict() for f in d.findings],
                "plcio": _plc_io_rows(d),
            }
            for d in dossiers
        ],
    }
    # JSON-level escape keeps raw "<" out of the <script> data block (no </script> breakouts)
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def _plc_io_rows(dossier: ProjectDossier) -> list[dict[str, object]]:
    """PLC I/O table rows: named PLC terminals + ladder/field devices on their nets."""
    rows: list[dict[str, object]] = []

    # Named PLC terminal rows (exact LOGO!/S7-1200 pin maps)
    for net in dossier.nets:
        for pin in net.pins:
            if pin.get("family") != "plc":
                continue
            name = str(pin.get("pin", ""))
            if name.startswith("I"):
                role = "input"
            elif name.startswith("Q"):
                role = "output"
            else:
                role = "power"
            rows.append(
                {
                    "role": role,
                    "label": name,
                    "type": "PLC terminal",
                    "net": net.name or f"NET {net.net_id}",
                    "plc": pin.get("label", ""),
                }
            )

    # Field devices and ladder operands
    for comp in dossier.components:
        if comp.type_code in ("10050", "10051", "8000", "8004", "8008", "8012"):
            role = "input"
        elif comp.type_code in ("10060", "10061", "10062", "9003", "9008"):
            role = "output"
        else:
            continue
        net_name = ""
        pin_name = ""
        for net in dossier.nets:
            for pin in net.pins:
                if pin.get("rec_id") == comp.rec_id:
                    net_name = net.name or f"NET {net.net_id}"
                    pin_name = str(pin.get("pin", ""))
                    break
            if net_name:
                break
        rows.append(
            {
                "role": role,
                "label": comp.label or f"REC {comp.rec_id}",
                "type": comp.description + (f" (pin {pin_name})" if pin_name else ""),
                "net": net_name or "-",
                "plc": "-",
            }
        )
    return rows


def render_dossier_html(dossiers: list[ProjectDossier], source_name: str = "") -> str:
    """Render the full standalone HTML dossier for one or more parsed sheets."""
    source_name = source_name or (dossiers[0].source if dossiers else "project")
    title = dossiers[0].sheet.titleblock.get("title", "") or source_name
    svg_blocks = "\n".join(
        f'<div class="sheet-card"><div class="sheet-head"><span class="sheet-name">'
        f"{html_mod.escape(d.source)}</span>"
        f'<span class="pill">{html_mod.escape(str(int(d.sheet.width)))} x '
        f'{html_mod.escape(str(int(d.sheet.height)))}</span></div>'
        f'<div class="sheet-body">{render_sheet_svg(d, embed=True)}</div></div>'
        for d in dossiers
    )
    tabs_html = "\n".join(
        f'<button class="tab-btn{" active" if i == 0 else ""}" data-tab="{tid}" '
        f'data-en="{en}" data-es="{es}">{en}</button>'
        for i, (tid, en, es) in enumerate(_TABS)
    )
    panels_html = "\n".join(
        f'<section class="tab-panel{" active" if tid == "schematics" else ""}" id="panel-{tid}">'
        f"</section>"
        for tid, _en, _es in _TABS
    )

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{CSP_META}
<title>{html_mod.escape(title)} - open-cimu dossier</title>
<style>
:root, [data-theme="light"] {{ --bg-canvas:#ECEEF2; --bg-surface:#F7F8FA; --bg-elevated:#FFFFFF;
 --ink-primary:#1E242B; --ink-secondary:#525D6B; --border:#CFD5DE; --accent-active:#2563EB;
 --accent-active-bg:#DBEAFE; --accent-error:#DC2626; --accent-warn:#D97706; --accent-info:#0369A1;
 --svg-bg:#FFFFFF; --svg-box:#FFFFFF; --svg-box-hdr:#E2E8F0; --svg-box-stroke:#525D6B;
 --svg-rail:#1E242B; --svg-wire:#525D6B; --svg-sym:#1E242B; --svg-sym-accent:#2563EB;
 --svg-var-lbl:#1E242B; --svg-pin-lbl:#525D6B; --svg-inst-lbl:#525D6B;
 --rail-24v:#2563EB; --rail-0v:#525D6B; --rail-l:#D97706; --rail-n:#0369A1; --rail-pe:#059669; }}
[data-theme="dark"] {{ --bg-canvas:#1C2026; --bg-surface:#252B33; --bg-elevated:#2D3540;
 --ink-primary:#E2E6EC; --ink-secondary:#98A2B3; --border:#38414D; --accent-active:#2563EB;
 --accent-active-bg:rgba(37,99,235,0.24); --accent-error:#DC2626; --accent-warn:#D97706;
 --accent-info:#0369A1; --svg-bg:#2D3540; --svg-box:#252B33; --svg-box-hdr:#333C48;
 --svg-box-stroke:#98A2B3; --svg-rail:#CBD5E1; --svg-wire:#98A2B3; --svg-sym:#E2E6EC;
 --svg-sym-accent:#60A5FA; --svg-var-lbl:#E2E6EC; --svg-pin-lbl:#98A2B3; --svg-inst-lbl:#93C3FD;
 --rail-24v:#60A5FA; --rail-0v:#98A2B3; --rail-l:#F59E0B; --rail-n:#38BDF8; --rail-pe:#34D399; }}
body {{ margin:0; background:var(--bg-canvas); color:var(--ink-primary);
 font-family:"Segoe UI",system-ui,-apple-system,Arial,sans-serif; font-size:14px; line-height:1.5; }}
header {{ display:flex; align-items:center; justify-content:space-between; gap:12px;
 min-height:49px; padding:6px 14px; background:var(--bg-surface);
 border-bottom:1px solid var(--border); flex-wrap:wrap; }}
h1 {{ font-size:16px; margin:0; font-weight:700; }}
.hdr-right {{ display:flex; gap:8px; align-items:center; }}
button, select {{ font-family:inherit; font-size:12px; font-weight:600; padding:4px 9px;
 border-radius:4px; border:1px solid var(--border); background:var(--bg-elevated);
 color:var(--ink-primary); cursor:pointer; }}
button:hover {{ border-color:#2563EB; }}
.seg {{ display:inline-flex; border:1px solid var(--border); border-radius:4px; overflow:hidden; }}
.seg button {{ border:0; border-radius:0; }}
.seg button.active {{ background:#2563EB; color:#FFFFFF; }}
main {{ padding:12px; max-width:none; }}
.kpis {{ display:flex; gap:8px; flex-wrap:wrap; margin:0 0 12px; }}
.kpi {{ display:inline-flex; align-items:center; gap:4px; height:26px; padding:0 10px;
 font-size:12px; font-weight:600; border-radius:4px; border:1px solid var(--border);
 background:var(--bg-elevated); color:var(--ink-primary);
 font-variant-numeric:tabular-nums; white-space:nowrap; }}
.tabbar {{ display:flex; gap:2px; padding:0 14px; border-bottom:1px solid var(--border);
 background:var(--bg-surface); flex-wrap:wrap; }}
.tab-btn {{ font-size:13px; font-weight:600; line-height:1.3; padding:8px 12px;
 border:0; border-bottom:2px solid transparent; border-radius:0; background:transparent; }}
.tab-btn.active {{ color:#1D4ED8; border-bottom:2px solid #2563EB; }}
[data-theme="dark"] .tab-btn.active {{ color:#93C3FD; }}
.tab-panel {{ display:none; padding:12px; }}
.tab-panel.active {{ display:block; }}
.card {{ background:var(--bg-elevated); border:1px solid var(--border); border-radius:6px;
 overflow:hidden; margin-bottom:12px; }}
.card-head {{ display:flex; align-items:center; justify-content:space-between; gap:8px;
 padding:8px 14px; min-height:44px; background:var(--bg-surface);
 border-bottom:1px solid var(--border); flex-wrap:wrap; }}
.card-title {{ font-size:14px; font-weight:700; }}
table {{ width:100%; border-collapse:collapse; }}
th {{ font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:0.04em;
 text-align:left; padding:7px 10px; background:var(--bg-surface); color:var(--ink-secondary);
 border-bottom:1px solid var(--border); }}
td {{ font-size:13px; font-weight:400; padding:7px 10px;
 border-bottom:1px solid var(--border); }}
tbody tr:hover td {{ background:var(--bg-surface); }}
td.mono, th.mono {{ font-family:ui-monospace,"Cascadia Code",Consolas,monospace; }}
td.num, th.num {{ font-variant-numeric:tabular-nums; }}
.badge {{ display:inline-flex; align-items:center; gap:4px; font-size:11px; font-weight:600;
 line-height:1.3; padding:2px 7px; border-radius:4px; border:1px solid; white-space:nowrap; }}
.badge-neutral {{ background:var(--bg-surface); border-color:var(--border); color:var(--ink-secondary); }}
.badge-error {{ background:#FEE2E2; border-color:#DC2626; color:#B91C1C; }}
[data-theme="dark"] .badge-error {{ background:rgba(220,38,38,0.22); border-color:#EF4444; color:#FCA5A5; }}
.badge-warning {{ background:#FEF3C7; border-color:#D97706; color:#B45309; }}
[data-theme="dark"] .badge-warning {{ background:rgba(217,119,6,0.22); border-color:#F59E0B; color:#FCD34D; }}
.badge-info {{ background:#E0F2FE; border-color:#0369A1; color:#0369A1; }}
[data-theme="dark"] .badge-info {{ background:rgba(3,105,161,0.24); border-color:#38BDF8; color:#93C3FD; }}
.sheet-card {{ background:var(--bg-elevated); border:1px solid var(--border); border-radius:6px;
 overflow:hidden; margin-bottom:12px; }}
.sheet-head {{ display:flex; align-items:center; justify-content:space-between; padding:8px 14px;
 background:var(--bg-surface); border-bottom:1px solid var(--border); }}
.sheet-name {{ font-size:14px; font-weight:700; }}
.pill {{ font-size:11px; font-weight:600; padding:2px 7px; border-radius:4px;
 border:1px solid var(--border); color:var(--ink-secondary);
 background:var(--bg-elevated); }}
.sheet-body {{ padding:8px 10px; overflow-x:auto; }}
.sheet-body svg {{ max-width:100%; height:auto; display:block; }}
.sheet-select {{ margin:0 0 12px; }}
.export-btns {{ display:flex; gap:10px; flex-wrap:wrap; padding:14px; }}
.export-btns button {{ padding:5px 10px; }}
.btn-primary {{ background:#2563EB; border-color:#2563EB; color:#FFFFFF; }}
footer {{ font-size:10.5px; line-height:1.3; padding:6px 14px; color:var(--ink-secondary);
 background:var(--bg-surface); border-top:1px solid var(--border); }}
</style>
</head>
<body>
<header>
  <h1 data-en="{html_mod.escape(title)}" data-es="{html_mod.escape(title)}">{html_mod.escape(title)}</h1>
  <div class="hdr-right">
    <span class="badge badge-info" data-en="Local-only inspector" data-es="Inspector solo local">Local-only inspector</span>
    <div class="seg" id="lang-seg">
      <button id="lang-en" class="active">EN</button><button id="lang-es">ES</button>
    </div>
    <button id="theme-toggle" data-en="Toggle Theme" data-es="Cambiar tema">Toggle Theme</button>
  </div>
</header>
<div class="tabbar" id="tabbar">
{tabs_html}
</div>
<main>
  <div class="kpis" id="kpis"></div>
  <div id="schematics-wrap">{svg_blocks}</div>
  {panels_html}
</main>
<footer data-en="open-cimu - clean-room CADe_SIMU inspector (MIT). Not affiliated with the CADe_SIMU author. Read-only offline inspection only." data-es="open-cimu - inspector clean-room de CADe_SIMU (MIT). Sin afiliacion con el autor de CADe_SIMU. Solo inspeccion offline de lectura.">open-cimu - clean-room CADe_SIMU inspector (MIT). Not affiliated with the CADe_SIMU author. Read-only offline inspection only.</footer>
<script type="application/json" id="cimu-data">{_payload(dossiers, source_name)}</script>
<script>
(function () {{
  "use strict";
  var dataEl = document.getElementById("cimu-data");
  var payload = JSON.parse(dataEl.textContent);
  var sheet = payload.sheets[0] || {{summary: {{}}}};
  var summary = sheet.summary || {{}};

  function el(tag, cls, text) {{
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }}
  function badge(sev, text) {{
    var b = el("span", "badge badge-" + (sev || "neutral"), text);
    return b;
  }}
  function esc(v) {{
    return v === null || v === undefined ? "" : String(v);
  }}
  function csvSafe(v) {{
    var t = esc(v);
    if (/^[=+@\\t\\r]/.test(t)) return "'" + t;
    return t;
  }}
  function download(name, text, mime) {{
    var blob = new Blob([text], {{type: mime}});
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = name;
    document.body.appendChild(a);
    a.click();
    setTimeout(function () {{ URL.revokeObjectURL(a.href); a.remove(); }}, 0);
  }}

  // KPI pills
  var kpiMap = [
    ["records", "Records", "Registros"], ["components", "Components", "Componentes"],
    ["wires", "Wires", "Cables"], ["junctions", "Junctions", "Uniones"],
    ["nets", "Nets", "Nets"], ["plc_modules", "PLC Modules", "Modulos PLC"],
    ["pneumatic_cylinders", "Cylinders", "Cilindros"],
    ["findings_error", "Errors", "Errores"],
    ["findings_warning", "Warnings", "Avisos"],
    ["findings_info", "Info", "Info"]
  ];
  var kpis = document.getElementById("kpis");
  kpiMap.forEach(function (k) {{
    var pill = el("span", "kpi");
    var lbl = el("span", "kpi-lbl", k[1]);
    lbl.dataset.en = k[1]; lbl.dataset.es = k[2];
    lbl.style.cssText = "color:var(--ink-secondary);font-weight:500";
    pill.appendChild(lbl);
    pill.appendChild(el("span", "", summary[k[0]] !== undefined ? summary[k[0]] : 0));
    kpis.appendChild(pill);
  }});

  function table(headers, rows, monoCols) {{
    var card = el("div", "card");
    var tableEl = document.createElement("table");
    var thead = document.createElement("thead");
    var trh = document.createElement("tr");
    headers.forEach(function (h) {{
      var th = el("th", monoCols && monoCols.indexOf(h) >= 0 ? "mono" : "", h);
      trh.appendChild(th);
    }});
    thead.appendChild(trh);
    tableEl.appendChild(thead);
    var tbody = document.createElement("tbody");
    rows.forEach(function (row) {{
      var tr = document.createElement("tr");
      row.forEach(function (cell, ci) {{
        var td = el("td", monoCols && monoCols.indexOf(headers[ci]) >= 0 ? "mono" : "");
        if (cell && cell.__badge) {{ td.appendChild(badge(cell.sev, cell.text)); }}
        else {{ td.textContent = esc(cell); }}
        tr.appendChild(td);
      }});
      tbody.appendChild(tr);
    }});
    tableEl.appendChild(tbody);
    card.appendChild(tableEl);
    return card;
  }}

  function renderComponents() {{
    var rows = sheet.components.map(function (c) {{
      return [c.rec_id, c.type_code, c.label, c.description,
        c.x, c.y, c.w, c.h, c.net1, c.net2,
        {{__badge: true, sev: c.mapped ? "info" : "warning",
          text: c.mapped ? "MAPPED" : "UNMAPPED"}}];
    }});
    return table(["rec_id", "type_code", "label", "description", "x", "y", "w", "h",
      "net1", "net2", "status"], rows, ["type_code", "label", "x", "y"]);
  }}

  function renderNetlist() {{
    var rows = sheet.nets.map(function (n) {{
      return [n.net_id, n.name || (n.rail || "-"), n.points.length,
        n.wire_ids.join(", "), n.pins.map(function (p) {{ return p.label || p.type_code; }}).join(", ") || "-"];
    }});
    return table(["net_id", "name", "points", "wire_ids", "pins"], rows, ["name", "wire_ids"]);
  }}

  function renderPlcIo() {{
    var rows = (sheet.plcio || []).map(function (r) {{
      return [r.label, {{__badge: true, sev: r.role === "output" ? "warning" : "info",
        text: r.role.toUpperCase()}}, r.type, r.net, r.plc];
    }});
    return table(["label", "role", "type", "net", "plc"], rows, ["label", "net"]);
  }}

  function renderLint() {{
    var rows = sheet.findings.map(function (f) {{
      return [f.code, {{__badge: true, sev: f.severity, text: f.severity.toUpperCase()}},
        f.message, f.rec_id === null ? "-" : f.rec_id];
    }});
    if (!rows.length) {{
      rows = [["-", {{__badge: true, sev: "info", text: "CLEAN"}}, "No findings", "-"]];
    }}
    return table(["code", "severity", "message", "rec_id"], rows, ["code"]);
  }}

  function renderExport() {{
    var wrap = el("div", "export-btns");
    var btnJson = el("button", "btn-primary", "Download project.json");
    btnJson.dataset.en = "Download project.json"; btnJson.dataset.es = "Descargar project.json";
    btnJson.addEventListener("click", function () {{
      download("project.json", JSON.stringify(payload, null, 2), "application/json");
    }});
    var btnCsv = el("button", "", "Download bom.csv");
    btnCsv.dataset.en = "Download bom.csv"; btnCsv.dataset.es = "Descargar bom.csv";
    btnCsv.addEventListener("click", function () {{
      var lines = [["rec_id", "type_code", "label", "family", "description", "x", "y",
        "net1", "net2"].join(",")];
      sheet.components.forEach(function (c) {{
        lines.push([c.rec_id, c.type_code, c.label, c.family, c.description, c.x, c.y,
          c.net1, c.net2].map(csvSafe).join(","));
      }});
      download("bom.csv", lines.join("\\n"), "text/csv");
    }});
    wrap.appendChild(btnJson);
    wrap.appendChild(btnCsv);
    var note = el("p", "", "CSV cells are formula-neutralized (=, +, -, @ prefixes).");
    note.dataset.en = "CSV cells are formula-neutralized (=, +, -, @ prefixes).";
    note.dataset.es = "Las celdas CSV se neutralizan contra inyeccion de formulas (=, +, -, @).";
    note.style.cssText = "color:var(--ink-secondary);font-size:12px";
    wrap.appendChild(note);
    return wrap;
  }}

  var renderers = {{
    components: renderComponents, netlist: renderNetlist, plcio: renderPlcIo,
    lint: renderLint, export: renderExport
  }};
  Object.keys(renderers).forEach(function (tid) {{
    var panel = document.getElementById("panel-" + tid);
    if (panel) panel.appendChild(renderers[tid]());
  }});

  // Tabs
  var tabbar = document.getElementById("tabbar");
  var schematicsWrap = document.getElementById("schematics-wrap");
  tabbar.addEventListener("click", function (ev) {{
    var btn = ev.target.closest(".tab-btn");
    if (!btn) return;
    document.querySelectorAll(".tab-btn").forEach(function (b) {{ b.classList.remove("active"); }});
    btn.classList.add("active");
    var tid = btn.dataset.tab;
    document.querySelectorAll(".tab-panel").forEach(function (p) {{
      p.classList.remove("active");
    }});
    var panel = document.getElementById("panel-" + tid);
    if (panel) panel.classList.add("active");
    schematicsWrap.style.display = tid === "schematics" ? "" : "none";
  }});

  // Theme toggle
  var root = document.documentElement;
  function setTheme(theme) {{
    root.dataset.theme = theme;
    try {{ localStorage.setItem("cimu-theme", theme); }} catch (e) {{ /* private mode */ }}
  }}
  var saved = null;
  try {{ saved = localStorage.getItem("cimu-theme"); }} catch (e) {{ /* private mode */ }}
  if (saved) setTheme(saved);
  document.getElementById("theme-toggle").addEventListener("click", function () {{
    setTheme(root.dataset.theme === "dark" ? "light" : "dark");
  }});

  // Language toggle (EN/ES)
  function setLang(lang) {{
    document.querySelectorAll("[data-en]").forEach(function (node) {{
      if (node.dataset.en) node.textContent = lang === "es" ? node.dataset.es : node.dataset.en;
    }});
    document.documentElement.lang = lang;
    document.getElementById("lang-en").classList.toggle("active", lang === "en");
    document.getElementById("lang-es").classList.toggle("active", lang === "es");
    try {{ localStorage.setItem("cimu-lang", lang); }} catch (e) {{ /* private mode */ }}
  }}
  var savedLang = null;
  try {{ savedLang = localStorage.getItem("cimu-lang"); }} catch (e) {{ /* private mode */ }}
  if (savedLang) setLang(savedLang);
  document.getElementById("lang-en").addEventListener("click", function () {{ setLang("en"); }});
  document.getElementById("lang-es").addEventListener("click", function () {{ setLang("es"); }});
}})();
</script>
</body>
</html>
"""


__all__ = [
    "CSP_META",
    "csv_safe_cell",
    "export_csv",
    "export_json",
    "render_dossier_html",
]
