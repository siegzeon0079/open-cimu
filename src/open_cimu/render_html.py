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
from functools import lru_cache
from importlib.resources import files

from open_cimu import __version__
from open_cimu.logic_svg import render_logic_svgs
from open_cimu.model import ProjectDossier
from open_cimu.plcopen_xml import export_plcopen_xml
from open_cimu.render_svg import render_sheet_svg

CSP_META = (
    '<meta http-equiv="Content-Security-Policy" '
    "content=\"default-src 'none'; style-src 'unsafe-inline'; "
    "script-src 'unsafe-inline'; img-src data:;\">"
)

_JS_ASSETS = (
    "dossier_state.js",
    "dossier_views.js",
    "dossier_exports.js",
    "dossier_interactions.js",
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


@lru_cache(maxsize=1)
def _load_css() -> str:
    return files("open_cimu.assets").joinpath("dossier.css").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def _load_js() -> str:
    assets = files("open_cimu.assets")
    return "\n".join(
        assets.joinpath(name).read_text(encoding="utf-8").rstrip("\n")
        for name in _JS_ASSETS
    )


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
            f'<div class="hdr-right">'
            f'<span class="pill">Sheet {i + 1}/{len(dossiers)}</span>'
            f'<span class="pill">{html_mod.escape(str(int(d.sheet.width)))} x '
            f'{html_mod.escape(str(int(d.sheet.height)))}</span>'
            f'<div class="seg sheet-zoom" role="group" aria-label="Zoom">'
            f'<button type="button" class="active" data-zoom-fit data-en="Fit" data-es="Ajustar">Fit</button>'
            f'<button type="button" data-zoom-100 data-en="100%" data-es="100%">100%</button>'
            f'</div>'
            f'<button type="button" class="save-png-btn" data-copy-sheet="{i}" '
            f'data-en="Copy PNG" data-es="Copiar PNG">Copy PNG</button>'
            f'<button type="button" class="save-png-btn" data-save-sheet="{i}" '
            f'data-en="Save PNG" data-es="Guardar PNG">Save PNG</button>'
            f'<button type="button" class="save-png-btn" data-dl-sheet="{i}" '
            f'data-en="Download SVG" data-es="Descargar SVG">Download SVG</button>'
            f'</div></div>'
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
    css = _load_css().rstrip("\n")
    js = _load_js().rstrip("\n").replace("__ES_MESSAGES__", json.dumps(_ES_MESSAGES))
    sheet_select_hidden = " hidden" if len(dossiers) <= 1 else ""
    plcopen_payload = json.dumps(
        {"xml": export_plcopen_xml(dossiers, project_name=source_name, product_version=__version__)},
        ensure_ascii=False,
    ).replace("<", "\\u003c")

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light" data-layout="classic">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{CSP_META}
<title>{html_mod.escape(title)} - open-cimu dossier</title>
<style>
{css}
</style>
</head>
<body>
<header>
  <div class="hdr-title">
    <h1>{html_mod.escape(title)}</h1>
    <div class="dossier-sub" id="dossier-sub"></div>
  </div>
  <div class="kpis hdr-kpis" id="kpis"></div>
  <div class="hdr-right">
    <select id="sheet-select" class="sheet-select" aria-label="Sheet selector"{sheet_select_hidden}></select>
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
  <div id="schematics-wrap">{svg_blocks}</div>
  <div id="logic-svg-store" style="display:none">{logic_store_html}</div>
  {panels_html}
</main>
<div class="compact-shell" id="compact-shell"></div>
<footer data-en="open-cimu - clean-room CADe_SIMU inspector (MIT). Not affiliated with the CADe_SIMU author. Read-only offline inspection only." data-es="open-cimu - inspector clean-room de CADe_SIMU (MIT). Sin afiliacion con el autor de CADe_SIMU. Solo inspeccion offline de lectura.">open-cimu - clean-room CADe_SIMU inspector (MIT). Not affiliated with the CADe_SIMU author. Read-only offline inspection only.</footer>
<script type="application/json" id="cimu-data">{_payload(dossiers, source_name)}</script>
<script type="application/json" id="cimu-plcopen">{plcopen_payload}</script>
<script>
{js}
</script>
</body>
</html>
"""


__all__ = ["CSP_META", "ES_MESSAGES", "render_dossier_html"]
