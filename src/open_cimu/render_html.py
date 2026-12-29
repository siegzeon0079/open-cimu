"""Standalone ISA-101.01 HTML dossier renderer (thin presentation layer only).

Consumes fully analyzed :class:`ProjectDossier` objects — no analysis, lint,
or serialization logic lives here (see ``analysis.py`` and ``export.py``).
The dossier is a single self-contained ``.html`` file: inline CSS (ISA-101
tokens), inline JS (tab navigation, per-sheet selector, theme/language
persistence, project-wide CSV/JSON/ST export via the shared neutralization
rules), a restrictive CSP meta header, and the analyzed payload embedded as
JSON. Zero external resources and zero ``innerHTML`` (pure DOM construction).

Multi-sheet dossiers (several CADe_SIMU streams in one ``.zip``) render every
sheet's SVG and offer a localized sheet selector that switches the active
sheet across all tabs and the header KPI pills; exports always cover the
whole project (``sheet`` CSV column, ``(* Sheet N: ... *)`` ST headers).
"""

from __future__ import annotations

import html as html_mod
import json

from open_cimu import __version__
from open_cimu.logic_svg import render_logic_svgs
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

# EN -> ES message templates for the lint rule + parse finding codes
# ({d1}, {d2}, {d3} map to the |-separated detail fields).
_ES_MESSAGES = {
    "CIM001": "codigo de tipo no mapeado {d1} (geometria, etiqueta y nets preservadas)",
    "CIM002": "registro truncado o malformado ({d1} tokens)",
    "CIM003": "la net geometrica fusiona ids de net declarados {d1}",
    "CIM004": "el id de net declarado {d1} esta dividido en {d2} nets geometricas desconectadas",
    "CIM005": "{d1} cable(s) con net_id=0 recuperados por geometria",
    "CIM006": "trailer $$$ ausente o tamano de hoja invalido",
    "CIM008": "id de registro duplicado (claveado por idx secuencial)",
    "wired_input_unused_in_logic": "la entrada cableada {d1} ({d2} en {d3}) nunca se usa en la logica Ladder/FBD",
    "wired_output_undriven_in_logic": "la salida cableada {d1} ({d2} en {d3}) no esta accionada por ninguna bobina o puerta Ladder/FBD",
    "logic_input_unwired_on_plc": "el contacto {d1} referencia la entrada {d1} que no esta cableada en el modulo PLC",
    "logic_output_unwired_on_plc": "la bobina {d1} acciona la salida {d1} que no esta cableada en el modulo PLC",
    "duplicate_normal_coil": "{d2} bobinas normales '=' comparten la etiqueta {d1} (use bobinas S/R para enclavamiento)",
    "case_mismatch_tags": "la etiqueta '{d1}' tambien aparece como {d2} (diferencia de mayusculas)",
    "solenoid_shared_across_cylinders": "el solenoide {d1} esta compartido entre los cilindros {d2}",
}

ES_MESSAGES = _ES_MESSAGES


def _payload(dossiers: list[ProjectDossier], source_name: str) -> str:
    data = {
        "source": source_name,
        "version": __version__,
        "sheets": [d.to_dict() for d in dossiers],
    }
    # JSON-level escape keeps raw "<" out of the <script> data block
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def render_dossier_html(dossiers: list[ProjectDossier], source_name: str = "") -> str:
    """Render the full standalone HTML dossier for one or more analyzed sheets."""
    source_name = source_name or (dossiers[0].source if dossiers else "project")
    title = dossiers[0].sheet.titleblock.get("title", "") or source_name
    svg_parts: list[str] = []
    for i, d in enumerate(dossiers):
        hidden = "" if i == 0 else ' style="display:none"'
        svg_parts.append(
            f'<div class="sheet-card" data-sheet-index="{i}"{hidden}>'
            f'<div class="sheet-head"><span class="sheet-name">{html_mod.escape(d.source)}</span>'
            f'<span class="pill">Sheet {i + 1}/{len(dossiers)}</span>'
            f'<span class="pill">{html_mod.escape(str(int(d.sheet.width)))} x '
            f'{html_mod.escape(str(int(d.sheet.height)))}</span></div>'
            f'<div class="sheet-body">{render_sheet_svg(d, embed=True)}</div></div>'
        )
    svg_blocks = "\n".join(svg_parts)
    logic_store_parts: list[str] = []
    for i, d in enumerate(dossiers):
        lad_svgs = "".join(render_logic_svgs(d.equations, mode="lad"))
        fbd_svgs = "".join(render_logic_svgs(d.equations, mode="fbd"))
        logic_store_parts.append(
            f'<div data-logic-sheet="{i}" data-logic-mode="lad">{lad_svgs}</div>'
            f'<div data-logic-sheet="{i}" data-logic-mode="fbd">{fbd_svgs}</div>'
        )
    logic_store_html = "\n".join(logic_store_parts)
    tabs_html = "\n".join(
        f'<button class="tab-btn{" active" if i == 0 else ""}" data-tab="{tid}" '
        f'data-en="{en}" data-es="{es}">{en}</button>'
        for i, (tid, en, es) in enumerate(_TABS)
    )
    panels_html = "\n".join(
        f'<section class="tab-panel" id="panel-{tid}"></section>'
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
.sheet-select {{ height:28px; padding:0 26px 0 10px; font-size:12px; font-weight:600;
 border-radius:4px; border:1px solid var(--border); background-color:var(--bg-elevated);
 color:var(--ink-primary); }}
.sheet-select:focus-visible {{ outline:2px solid #2563EB; }}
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
 background:var(--bg-surface); border-bottom:1px solid var(--border); gap:8px; }}
.sheet-name {{ font-size:14px; font-weight:700; }}
.pill {{ font-size:11px; font-weight:600; padding:2px 7px; border-radius:4px;
 border:1px solid var(--border); color:var(--ink-secondary);
 background:var(--bg-elevated); }}
.sheet-body {{ padding:8px 10px; overflow-x:auto; }}
.sheet-body svg {{ max-width:100%; height:auto; display:block; }}
.st-well {{ background:#F1F3F6; color:#1E242B; font-family:ui-monospace,"Cascadia Code",Consolas,monospace;
 font-size:13px; line-height:1.5; padding:12px 14px; margin:0; overflow-x:auto; white-space:pre; }}
[data-theme="dark"] .st-well {{ background:#161A20; color:#E2E6EC; }}
.logic-svg-list {{ padding:10px 12px; overflow-x:auto; }}
.logic-svg {{ max-width:100%; height:auto; display:block; margin:0 0 10px;
 border:1px solid var(--border); border-radius:4px; }}
.logic-svg:last-child {{ margin-bottom:0; }}
.logic-svg.wide-svg {{ max-width:none; }}
.export-btns {{ display:flex; gap:10px; flex-wrap:wrap; padding:14px; align-items:center; }}
.export-btns button {{ padding:5px 10px; }}
.btn-primary {{ background:#2563EB; border-color:#2563EB; color:#FFFFFF; }}
.xref-filter {{ font-family:inherit; font-size:12px; font-weight:600; padding:4px 10px;
 border-radius:4px; border:1px solid var(--border); background:var(--bg-elevated);
 color:var(--ink-primary); min-width:260px; }}
.xref-filter:focus-visible {{ outline:2px solid #2563EB; }}
footer {{ font-size:10.5px; line-height:1.3; padding:6px 14px; color:var(--ink-secondary);
 background:var(--bg-surface); border-top:1px solid var(--border); }}
</style>
</head>
<body>
<header>
  <h1>{html_mod.escape(title)}</h1>
  <div class="hdr-right">
    <select id="sheet-select" class="sheet-select" aria-label="Sheet selector"></select>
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
  <div id="logic-svg-store" style="display:none">{logic_store_html}</div>
  {panels_html}
</main>
<footer data-en="open-cimu - clean-room CADe_SIMU inspector (MIT). Not affiliated with the CADe_SIMU author. Read-only offline inspection only." data-es="open-cimu - inspector clean-room de CADe_SIMU (MIT). Sin afiliacion con el autor de CADe_SIMU. Solo inspeccion offline de lectura.">open-cimu - clean-room CADe_SIMU inspector (MIT). Not affiliated with the CADe_SIMU author. Read-only offline inspection only.</footer>
<script type="application/json" id="cimu-data">{_payload(dossiers, source_name)}</script>
<script>
(function () {{
  "use strict";
  var ES_MESSAGES = {json.dumps(_ES_MESSAGES)};
  var payload = JSON.parse(document.getElementById("cimu-data").textContent);
  var multiSheet = payload.sheets.length > 1;
  var activeIdx = 0;
  var lang = "en";
  var activeTab = "schematics";
  var logicMode = "lad";

  function sheet() {{ return payload.sheets[activeIdx]; }}
  function el(tag, cls, text) {{
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }}
  function badge(sev, text) {{
    return el("span", "badge badge-" + (sev === "warning" ? "warning" : sev === "error" ? "error" : "info"), text);
  }}
  function esc(v) {{ return v === null || v === undefined ? "" : String(v); }}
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
  function localize(code, message, detail) {{
    var tpl = ES_MESSAGES[code];
    if (!tpl) return message;
    var d = String(detail || "").split("|");
    return tpl.replace("{{d1}}", d[0] || "").replace("{{d2}}", d[1] || "")
              .replace("{{d3}}", d[2] || "");
  }}

  // KPI pills (values update from the ACTIVE sheet; sheet count is project-wide)
  var kpiMap = [
    ["records", "Records", "Registros"], ["components", "Components", "Componentes"],
    ["wires", "Wires", "Cables"], ["nets", "Nets", "Nets"],
    ["coils_solved", "Coils Solved", "Bobinas Resueltas"],
    ["plc_inputs_mapped", "PLC Inputs", "Entradas PLC"],
    ["plc_outputs_mapped", "PLC Outputs", "Salidas PLC"],
    ["pneumatic_links", "Cyl. Links", "Enlaces Cil."],
    ["findings_error", "Errors", "Errores"], ["findings_warning", "Warnings", "Avisos"],
    ["lint_warning", "Lint Warnings", "Avisos Lint"], ["lint_info", "Lint Info", "Info Lint"]
  ];
  var kpis = document.getElementById("kpis");
  kpiMap.forEach(function (k) {{
    var pill = el("span", "kpi");
    var lbl = el("span", "kpi-lbl", k[1]);
    lbl.dataset.en = k[1]; lbl.dataset.es = k[2];
    lbl.style.cssText = "color:var(--ink-secondary);font-weight:500";
    pill.appendChild(lbl);
    pill.appendChild(el("span", "kpi-val", 0));
    pill.querySelector(".kpi-val").dataset.kpi = k[0];
    kpis.appendChild(pill);
  }});
  if (multiSheet) {{
    var totalPill = el("span", "kpi");
    var lbl = el("span", "kpi-lbl", "Sheets");
    lbl.dataset.en = "Sheets"; lbl.dataset.es = "Hojas";
    lbl.style.cssText = "color:var(--ink-secondary);font-weight:500";
    totalPill.appendChild(lbl);
    totalPill.appendChild(el("span", "", payload.sheets.length));
    kpis.appendChild(totalPill);
  }}
  function updateKpis() {{
    var summary = sheet().summary || {{}};
    kpis.querySelectorAll("[data-kpi]").forEach(function (node) {{
      var key = node.dataset.kpi;
      node.textContent = summary[key] !== undefined ? summary[key] : 0;
    }});
  }}

  function table(headers, rows, monoCols) {{
    var card = el("div", "card");
    var tableEl = document.createElement("table");
    var thead = document.createElement("thead");
    var trh = document.createElement("tr");
    headers.forEach(function (h) {{
      trh.appendChild(el("th", monoCols && monoCols.indexOf(h) >= 0 ? "mono" : "", h));
    }});
    thead.appendChild(trh);
    tableEl.appendChild(thead);
    var tbody = document.createElement("tbody");
    rows.forEach(function (row) {{
      var tr = document.createElement("tr");
      row.forEach(function (cell, ci) {{
        var td = el("td", monoCols && monoCols.indexOf(headers[ci]) >= 0 ? "mono" : "");
        if (cell && cell.__badge) {{ td.appendChild(badge(cell.sev, cell.text)); }}
        else if (cell && cell.__loc) {{
          td.dataset.lintCode = cell.code;
          td.dataset.lintMessage = cell.message;
          td.dataset.lintDetail = cell.detail || "";
          td.textContent = cell.message;
        }}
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
    var wrap = el("div");
    var groups = sheet().bom_groups || [];
    var gCard = el("div", "card");
    var gHead = el("div", "card-head");
    var gTitle = el("span", "card-title", "BOM Summary by Type Code");
    gTitle.dataset.en = "BOM Summary by Type Code";
    gTitle.dataset.es = "Resumen BOM por tipo";
    gHead.appendChild(gTitle);
    gHead.appendChild(el("span", "pill", groups.length));
    gCard.appendChild(gHead);
    var gRows = groups.map(function (g) {{
      return [g.type_code, g.family, g.count, g.unlabeled_count,
        (g.tags || []).join("; ") || "-"];
    }});
    if (!gRows.length) {{
      gRows = [["-", "-", 0, 0, "-"]];
    }}
    gCard.appendChild(table(["Type", "Family", "Qty", "Unlabeled", "Tags"],
      gRows, ["Type", "Tags"]));
    wrap.appendChild(gCard);
    var rows = sheet().components.map(function (c) {{
      return [c.rec_id, c.type_code, c.label, c.description,
        c.x, c.y, c.w, c.h, c.net1, c.net2,
        {{__badge: true, sev: c.mapped ? "info" : "warning",
          text: c.mapped ? "MAPPED" : "UNMAPPED"}}];
    }});
    wrap.appendChild(table(["rec_id", "type_code", "label", "description", "x", "y", "w", "h",
      "net1", "net2", "status"], rows, ["type_code", "label", "x", "y"]));
    return wrap;
  }}

  function renderNetlist() {{
    var rows = sheet().nets.map(function (n) {{
      return [n.net_id, n.name || (n.rail || "-"), n.points.length,
        n.wire_idxs.join(", "),
        n.pins.map(function (p) {{ return (p.label || p.type_code) + ":" + p.pin; }}).join(", ") || "-"];
    }});
    return table(["net_id", "name", "points", "wire_idxs", "pins"], rows, ["name", "wire_idxs"]);
  }}

  function renderPlcIo() {{
    var wrap = el("div");
    var rows = (sheet().plc_io || []).map(function (ch) {{
      return [ch.plc_label + " (" + ch.plc_type + ")", ch.terminal,
        {{__badge: true, sev: ch.direction === "output" ? "warning" : "info",
          text: ch.direction.toUpperCase()}},
        ch.field_device || "-", ch.pneumatic || "-", ch.logic_usage,
        {{__badge: true, sev: ch.mapped ? "info" : "warning",
          text: ch.mapped ? "MAPPED" : "UNWIRED"}}];
    }});
    if (!rows.length) {{
      rows = [["-", "-", {{__badge: true, sev: "info", text: "NONE"}},
        "-", "-", "no PLC module terminals wired on this sheet", "-"]];
    }}
    wrap.appendChild(table(["plc", "terminal", "dir", "field device",
      "pneumatic link", "logic usage", "status"], rows, ["terminal", "field device"]));
    var eqs = (sheet().equations || []).filter(function (e) {{ return e.solved; }});
    if (eqs.length) {{
      var card = el("div", "card");
      var head = el("div", "card-head");
      var t1 = el("span", "card-title", "Boolean / ST Rung Equations");
      t1.dataset.en = "Boolean / ST Rung Equations";
      t1.dataset.es = "Ecuaciones de Rung Booleanas / ST";
      head.appendChild(t1);
      var controls = el("div", "hdr-right");
      var seg = el("div", "seg");
      var btnLad = el("button", logicMode === "lad" ? "active" : "", "LAD");
      var btnFbd = el("button", logicMode === "fbd" ? "active" : "", "FBD");
      seg.appendChild(btnLad);
      seg.appendChild(btnFbd);
      controls.appendChild(seg);
      controls.appendChild(el("span", "pill", eqs.length + " / " + (sheet().equations || []).length));
      head.appendChild(controls);
      card.appendChild(head);
      var well = el("pre", "st-well");
      well.textContent = eqs.map(function (e) {{ return e.st; }}).join("\\n");
      card.appendChild(well);
      var svgList = el("div", "logic-svg-list");
      function refreshLogicSvgs() {{
        btnLad.classList.toggle("active", logicMode === "lad");
        btnFbd.classList.toggle("active", logicMode === "fbd");
        var src = document.querySelector(
          '#logic-svg-store [data-logic-sheet="' + activeIdx + '"][data-logic-mode="' + logicMode + '"]'
        );
        svgList.replaceChildren();
        if (src) {{
          Array.prototype.forEach.call(src.children, function (node) {{
            svgList.appendChild(node.cloneNode(true));
          }});
        }}
      }}
      btnLad.addEventListener("click", function () {{ logicMode = "lad"; refreshLogicSvgs(); }});
      btnFbd.addEventListener("click", function () {{ logicMode = "fbd"; refreshLogicSvgs(); }});
      refreshLogicSvgs();
      card.appendChild(svgList);
      wrap.appendChild(card);
    }}
    var links = sheet().pneumatic_links || [];
    if (links.length) {{
      var card2 = el("div", "card");
      var head2 = el("div", "card-head");
      var t2 = el("span", "card-title", "Pneumatic Cross-Reference");
      t2.dataset.en = "Pneumatic Cross-Reference";
      t2.dataset.es = "Referencia Cruzada Neumatica";
      head2.appendChild(t2);
      head2.appendChild(el("span", "pill", links.length));
      card2.appendChild(head2);
      var rows2 = links.map(function (pl) {{
        return [pl.device_label,
          {{__badge: true, sev: "info", text: pl.device_kind === "solenoid" ? "SOLENOID" : "LIMIT SW"}},
          pl.cylinders.map(function (c) {{ return c.label + " (" + c.role + ")"; }}).join(", "),
          pl.plc_terminal || "-", pl.logic_usage];
      }});
      card2.appendChild(table(["device", "kind", "cylinders (role)", "plc", "logic usage"],
        rows2, ["device", "cylinders (role)"]));
      wrap.appendChild(card2);
    }}
    var seq = sheet().pneumatic_sequence;
    if (seq && seq.cylinders && seq.cylinders.length) {{
      var card3 = el("div", {{ className: "card" }});
      var head3 = el("div", {{ className: "card-head" }});
      head3.appendChild(el("h3", null, lang === "es" ? "Secuencia neumatica de movimiento" : "Pneumatic Sequence of Motion"));
      head3.appendChild(el("span", {{ className: "badge " + (seq.notation ? "info" : "warning") }},
        seq.notation || (lang === "es" ? "Sin movimiento" : "No motion")));
      card3.appendChild(head3);
      if (seq.steps && seq.steps.length) {{
        var metaText = (seq.trigger_input ? ("Trigger: " + seq.trigger_input + "  ") : "")
          + (seq.cyclic ? (lang === "es" ? "[Ciclico]" : "[Cyclic]") : "");
        if (metaText) card3.appendChild(el("div", {{ className: "seq-meta", style: "margin:0 0 8px 0;font-size:12px;opacity:.85" }}, metaText));
        var rows3 = seq.steps.map(function (st) {{
          var lims = Object.keys(st.limit_states || {{}}).sort().map(function (k) {{
            return k + "=" + (st.limit_states[k] ? "1" : "0");
          }}).join(" ");
          return [String(st.step_index), st.notation || st.actions.join(", "),
            (st.active_outputs || []).join(", ") || "-",
            (st.active_relays || []).join(", ") || "-",
            lims || "-"];
        }});
        card3.appendChild(table(["Step", "Actions", "Active Outputs", "Active Relays", "Limit States"],
          rows3, ["Actions", "Active Outputs", "Active Relays"]));
      }}
      wrap.appendChild(card3);
    }}
    wrap.appendChild(renderXrefCard());
    return wrap;
  }}

  function renderXrefCard() {{
    var rowsAll = sheet().xref || [];
    var card = el("div", "card");
    var head = el("div", "card-head");
    var title = el("span", "card-title", "Label Cross-Reference");
    title.dataset.en = "Label Cross-Reference";
    title.dataset.es = "Referencia cruzada";
    head.appendChild(title);
    head.appendChild(el("span", "pill", rowsAll.length));
    var filter = el("input", "xref-filter");
    filter.type = "text";
    filter.dataset.phEn = "Filter labels, nets, connections...";
    filter.dataset.phEs = "Filtrar etiquetas, nets, conexiones...";
    filter.placeholder = filter.dataset.phEn;
    filter.setAttribute("aria-label", "Cross-reference filter");
    head.appendChild(filter);
    card.appendChild(head);
    var body = el("div");
    card.appendChild(body);
    function rebuild() {{
      var q = filter.value.trim().toLowerCase();
      var rows = rowsAll.filter(function (x) {{
        if (!q) return true;
        var hay = (x.label + " " + x.families.join(" ") + " " + x.type_codes.join(" ")
          + " " + x.nets.join(" ") + " " + x.connected_labels.join(" ")).toLowerCase();
        return hay.indexOf(q) >= 0;
      }}).map(function (x) {{
        return [x.label, x.component_count, x.families.join("; "),
          x.nets.join("; ") || "-", x.connected_labels.join("; ") || "-"];
      }});
      if (!rows.length) {{
        rows = [["-", 0, "-", "-", "-"]];
      }}
      body.replaceChildren(table(["label", "count", "families", "nets", "connected labels"],
        rows, ["label", "nets", "connected labels"]));
    }}
    filter.addEventListener("input", rebuild);
    rebuild();
    return card;
  }}

  function renderLint() {{
    var parseRows = (sheet().findings || []).map(function (f) {{
      return [f.code, {{__badge: true, sev: f.severity, text: f.severity.toUpperCase()}},
        {{__loc: true, code: f.code, message: f.message, detail: f.detail}}];
    }});
    var lintRows = (sheet().lint_findings || []).map(function (f) {{
      return [f.code, {{__badge: true, sev: f.severity, text: f.severity.toUpperCase()}},
        {{__loc: true, code: f.code, message: f.message, detail: f.detail}}];
    }});
    if (!parseRows.length && !lintRows.length) {{
      parseRows = [["-", {{__badge: true, sev: "info", text: "CLEAN"}},
        {{__loc: true, code: "", message: "No findings", detail: ""}}]];
    }}
    var wrap = el("div");
    if (parseRows.length) {{
      var c1 = el("div", "card");
      var h1 = el("div", "card-head");
      var t1 = el("span", "card-title", "Parse & Netlist Findings");
      t1.dataset.en = "Parse & Netlist Findings"; t1.dataset.es = "Hallazgos de Parse y Netlist";
      h1.appendChild(t1);
      c1.appendChild(h1);
      c1.appendChild(table(["code", "severity", "message"], parseRows, ["code"]));
      wrap.appendChild(c1);
    }}
    if (lintRows.length) {{
      var c2 = el("div", "card");
      var h2 = el("div", "card-head");
      var t2 = el("span", "card-title", "Rule-Based Lint");
      t2.dataset.en = "Rule-Based Lint"; t2.dataset.es = "Lint Basado en Reglas";
      h2.appendChild(t2);
      c2.appendChild(h2);
      c2.appendChild(table(["code", "severity", "message"], lintRows, ["code"]));
      wrap.appendChild(c2);
    }}
    return wrap;
  }}

  // Project-wide exports (ALL sheets; sheet column + ST headers when multi)
  function renderExport() {{
    var wrap = el("div", "export-btns");
    function btn(textEn, textEs, fn, primary) {{
      var b = el("button", primary ? "btn-primary" : "", textEn);
      b.dataset.en = textEn; b.dataset.es = textEs;
      b.addEventListener("click", fn);
      wrap.appendChild(b);
    }}
    btn("Download project.json", "Descargar project.json", function () {{
      download("project.json", JSON.stringify(payload, null, 2), "application/json");
    }}, true);
    btn("Download bom.csv", "Descargar bom.csv", function () {{
      var lines = [];
      if (multiSheet) lines.push(["sheet", "rec_id", "type_code", "label", "family",
        "description", "x", "y", "net1", "net2"].join(","));
      else lines.push(["rec_id", "type_code", "label", "family", "description", "x", "y",
        "net1", "net2"].join(","));
      payload.sheets.forEach(function (sh) {{
        sh.components.forEach(function (c) {{
          var row = [c.rec_id, c.type_code, c.label, c.family, c.description, c.x, c.y,
            c.net1, c.net2].map(csvSafe);
          if (multiSheet) row.unshift(csvSafe(sh.source));
          lines.push(row.join(","));
        }});
      }});
      download("bom.csv", lines.join("\\n"), "text/csv");
    }});
    btn("Download bom_grouped.csv", "Descargar bom_grouped.csv", function () {{
      var lines = [];
      if (multiSheet) lines.push(["sheet", "type_code", "family", "description",
        "count", "unlabeled_count", "tags"].join(","));
      else lines.push(["type_code", "family", "description", "count",
        "unlabeled_count", "tags"].join(","));
      payload.sheets.forEach(function (sh) {{
        (sh.bom_groups || []).forEach(function (g) {{
          var row = [g.type_code, g.family, g.description, g.count,
            g.unlabeled_count, (g.tags || []).join("; ")].map(csvSafe);
          if (multiSheet) row.unshift(csvSafe(sh.source));
          lines.push(row.join(","));
        }});
      }});
      download("bom_grouped.csv", lines.join("\\n"), "text/csv");
    }});
    btn("Download plc_io.csv", "Descargar plc_io.csv", function () {{
      var lines = [];
      if (multiSheet) lines.push(["sheet", "plc", "terminal", "direction", "field_device",
        "field_device_type", "net", "pneumatic", "logic_usage", "mapped"].join(","));
      else lines.push(["plc", "terminal", "direction", "field_device", "field_device_type",
        "net", "pneumatic", "logic_usage", "mapped"].join(","));
      payload.sheets.forEach(function (sh) {{
        (sh.plc_io || []).forEach(function (ch) {{
          var row = [ch.plc_label, ch.terminal, ch.direction, ch.field_device,
            ch.field_device_type, ch.net, ch.pneumatic, ch.logic_usage,
            ch.mapped ? "yes" : "no"].map(csvSafe);
          if (multiSheet) row.unshift(csvSafe(sh.source));
          lines.push(row.join(","));
        }});
      }});
      download("plc_io.csv", lines.join("\\n"), "text/csv");
    }});
    btn("Download xref.csv", "Descargar xref.csv", function () {{
      var lines = [];
      if (multiSheet) lines.push(["sheet", "label", "component_count", "families",
        "type_codes", "nets", "connected_labels"].join(","));
      else lines.push(["label", "component_count", "families", "type_codes",
        "nets", "connected_labels"].join(","));
      payload.sheets.forEach(function (sh) {{
        (sh.xref || []).forEach(function (x) {{
          var row = [x.label, x.component_count, x.families.join("; "),
            x.type_codes.join("; "), x.nets.join("; "),
            x.connected_labels.join("; ")].map(csvSafe);
          if (multiSheet) row.unshift(csvSafe(sh.source));
          lines.push(row.join(","));
        }});
      }});
      download("xref.csv", lines.join("\\n"), "text/csv");
    }});
    btn("Download sequence.csv", "Descargar sequence.csv", function () {{
      var lines = [];
      if (multiSheet) lines.push(["sheet", "step_index", "notation", "actions", "active_outputs", "active_relays", "limit_states"].join(","));
      else lines.push(["step_index", "notation", "actions", "active_outputs", "active_relays", "limit_states"].join(","));
      payload.sheets.forEach(function (sh) {{
        var seq = sh.pneumatic_sequence || {{}};
        (seq.steps || []).forEach(function (st) {{
          var lims = Object.keys(st.limit_states || {{}}).sort().map(function (k) {{
            return k + "=" + (st.limit_states[k] ? "1" : "0");
          }}).join("; ");
          var row = [st.step_index, st.notation, (st.actions || []).join(", "),
            (st.active_outputs || []).join(", "), (st.active_relays || []).join(", "), lims].map(csvSafe);
          if (multiSheet) row.unshift(csvSafe(sh.source));
          lines.push(row.join(","));
        }});
      }});
      download("sequence.csv", lines.join("\\n"), "text/csv");
    }});
    btn("Download logic.st", "Descargar logic.st", function () {{
      var out = [];
      payload.sheets.forEach(function (sh, i) {{
        if (multiSheet) out.push("(* Sheet " + (i + 1) + ": " + sh.source + " *)");
        out.push("(* open-cimu rung equations - " + sh.source + " *)");
        (sh.equations || []).forEach(function (e) {{
          out.push(e.solved ? e.st : "(* " + e.coil_label + ": unsolved rung *)");
        }});
      }});
      download("logic.st", out.join("\\n") + "\\n", "text/plain");
    }});
    var note = el("p", "", "CSV cells are formula-neutralized (=, +, -, @ prefixes).");
    note.dataset.en = "CSV cells are formula-neutralized (=, +, -, @ prefixes).";
    note.dataset.es = "Las celdas CSV se neutralizan contra inyeccion de formulas (=, +, -, @).";
    note.style.cssText = "color:var(--ink-secondary);font-size:12px;width:100%;margin:0";
    wrap.appendChild(note);
    return wrap;
  }}

  var renderers = {{
    components: renderComponents, netlist: renderNetlist, plcio: renderPlcIo,
    lint: renderLint, export: renderExport
  }};

  // Sheet selector: switches the active sheet across ALL tabs + header KPIs
  var sheetSelect = document.getElementById("sheet-select");
  function buildSheetOptions() {{
    sheetSelect.replaceChildren();
    payload.sheets.forEach(function (sh, i) {{
      var prefix = lang === "es" ? "Hoja " : "Sheet ";
      var opt = el("option", "", prefix + (i + 1) + ": " + sh.source);
      opt.value = String(i);
      sheetSelect.appendChild(opt);
    }});
    sheetSelect.value = String(activeIdx);
  }}
  function switchSheet(idx) {{
    activeIdx = idx;
    updateKpis();
    document.querySelectorAll("[data-sheet-index]").forEach(function (node) {{
      node.style.display = Number(node.dataset.sheetIndex) === activeIdx ? "" : "none";
    }});
    Object.keys(renderers).forEach(function (tid) {{
      var panel = document.getElementById("panel-" + tid);
      panel.replaceChildren(renderers[tid]());
    }});
    localizeLintMessages();
  }}
  sheetSelect.addEventListener("change", function () {{
    switchSheet(Number(sheetSelect.value));
  }});

  // Tabs
  var tabbar = document.getElementById("tabbar");
  var schematicsWrap = document.getElementById("schematics-wrap");
  tabbar.addEventListener("click", function (ev) {{
    var btn = ev.target.closest(".tab-btn");
    if (!btn) return;
    document.querySelectorAll(".tab-btn").forEach(function (b) {{ b.classList.remove("active"); }});
    btn.classList.add("active");
    activeTab = btn.dataset.tab;
    document.querySelectorAll(".tab-panel").forEach(function (p) {{
      p.classList.remove("active");
    }});
    var panel = document.getElementById("panel-" + activeTab);
    if (panel) panel.classList.add("active");
    schematicsWrap.style.display = activeTab === "schematics" ? "" : "none";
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

  // Language toggle (EN/ES) with lint + sheet selector localization
  function localizeLintMessages() {{
    document.querySelectorAll("[data-lint-code]").forEach(function (td) {{
      var code = td.dataset.lintCode;
      var message = td.dataset.lintMessage;
      var detail = td.dataset.lintDetail || "";
      td.textContent = lang === "es" ? localize(code, message, detail) : message;
    }});
  }}
  function setLang(newLang) {{
    lang = newLang;
    document.querySelectorAll("[data-en]").forEach(function (node) {{
      if (node.dataset.en) node.textContent = lang === "es" ? node.dataset.es : node.dataset.en;
    }});
    document.querySelectorAll("[data-ph-en]").forEach(function (node) {{
      node.placeholder = lang === "es" ? node.dataset.phEs : node.dataset.phEn;
    }});
    document.documentElement.lang = lang;
    document.getElementById("lang-en").classList.toggle("active", lang === "en");
    document.getElementById("lang-es").classList.toggle("active", lang === "es");
    buildSheetOptions();
    localizeLintMessages();
    try {{ localStorage.setItem("cimu-lang", lang); }} catch (e) {{ /* private mode */ }}
  }}
  var savedLang = null;
  try {{ savedLang = localStorage.getItem("cimu-lang"); }} catch (e) {{ /* private mode */ }}
  if (savedLang) setLang(savedLang);
  document.getElementById("lang-en").addEventListener("click", function () {{ setLang("en"); }});
  document.getElementById("lang-es").addEventListener("click", function () {{ setLang("es"); }});

  // init: selector hidden for single-sheet projects
  sheetSelect.hidden = !multiSheet;
  buildSheetOptions();
  switchSheet(0);
}})();
</script>
</body>
</html>
"""


__all__ = ["CSP_META", "ES_MESSAGES", "render_dossier_html"]
