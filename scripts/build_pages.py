"""Build a static GitHub Pages showcase site with synthetic English-only demos.

Pure stdlib only: generates two synthetic CADe_SIMU streams in memory, runs them
through the normal open-cimu analysis + HTML dossier pipeline, and writes a
self-contained ISA-101 shell (`index.html`, `.nojekyll`, `demos/*.html`, and a
`wheels/open_cimu-<version>-py3-none-any.whl` packaged with stdlib `zipfile`
alone). The shell embeds a lazy client-side Pyodide drop zone: the CDN runtime
is fetched only when a user actually drops or selects a local `.cad` /
extensionless `CADe_SIMU*` / `.zip` file, which is then parsed fully in the
browser (the local wheel is unpacked into the Pyodide FS) and rendered into the
viewer through a Blob-URL iframe — zero CDN requests on initial page load.
Never reads local sample corpora.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html as html_mod
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from open_cimu import __version__
from open_cimu.analysis import analyze_dossier
from open_cimu.parser_cad import parse_stream
from open_cimu.render_html import render_dossier_html


def _component(
    rec_id: int,
    code: str,
    *,
    label: str = "",
    extra: str = "",
    flags: list[str] | None = None,
    x: int = 0,
    y: int = 0,
    x2: int = 0,
    y2: int = 0,
    bx: int = 0,
    by: int = 0,
    w: int = 0,
    h: int = 0,
    net1: int = 0,
    net2: int = 0,
    tail: str = "",
) -> str:
    if flags is None:
        flags = ["0"] * 8
    toks = [
        str(rec_id),
        f"{code}#{label}{extra}",
        *flags,
        str(x),
        str(y),
        str(x2),
        str(y2),
        str(bx),
        str(by),
        str(w),
        str(h),
        "0",
        "0",
        "0",
        "1",
        "0",
        str(net1),
        f"{net2}#{tail}",
    ]
    return "*".join(toks)


def _cylinder(
    rec_id: int,
    code: str,
    *,
    label: str = "",
    extra: str = "",
    x: int = 0,
    y: int = 0,
    bx: int = 0,
    by: int = 0,
    w: int = 0,
    h: int = 0,
    tail: str = "",
    valve_code: str = "6",
) -> str:
    toks = [
        str(rec_id),
        f"{code}#{label}{extra}",
        *["0"] * 9,
        str(x),
        str(y),
        "0",
        "0",
        str(bx),
        str(by),
        str(w),
        str(h),
        valve_code,
        "0",
        "0",
        "1",
        "0",
        "0",
        f"0#{tail}",
    ]
    return "*".join(toks)


def _wire(rec_id: int, *, x: int, y: int, x2: int, y2: int, net: int = 0) -> str:
    toks = [
        str(rec_id),
        "4018##########",
        *["0"] * 8,
        str(x),
        str(y),
        str(x2),
        str(y2),
        *["0"] * 9,
        str(net),
        "0#",
    ]
    return "*".join(toks)


def _build_stream(
    records: list[str],
    *,
    width: int = 400,
    height: int = 260,
    date: str = "29-Dec-2026",
    title: str = "DEMO PROJECT",
) -> str:
    body = "*".join(records)
    title_fields = [" ", " ", " ", " ", " ", " ", date, "1", "1", title, *["1"] * 14]
    titleblock = "*".join(title_fields)
    return (
        f"CADe_SIMU*{body}*$$$*1*1*1*2*3*0*1*0*0*{width}*{height}"
        f"&&&*{titleblock}***$$$&&&"
    )


def build_demo_latch_logo() -> str:
    """Synthetic stop/start seal-in ladder rung with LOGO! PLC I/O wiring."""
    return _build_stream(
        [
            _component(1, "3008", label="-X", extra="#########", x=20, y=20, bx=-12, by=-9, w=6, h=3),
            _component(2, "8000", label="START", extra="##13#14######", x=40, y=20, bx=-18, by=-3, w=6, h=15),
            _component(3, "8004", label="STOP", extra="##11#12######", x=70, y=20, bx=-18, by=-3, w=6, h=15),
            _component(
                4, "10202", label="PLC1", extra="#########",
                x=36, y=51, bx=-3, by=-3, w=87, h=105, tail="192.168.0.10",
            ),
            _component(5, "9008", label="LAMP1", extra="##X1#X2######", x=48, y=180, bx=-15, by=-3, w=9, h=15),
            _component(6, "3009", label="-X", extra="#########", x=54, y=140, bx=-12, by=-9, w=6, h=3),
            # Wiring field devices to PLC1 I1/I2 and Q1
            _wire(7, x=20, y=20, x2=70, y2=20, net=1),
            _wire(8, x=40, y=32, x2=60, y2=32, net=2),
            _wire(9, x=60, y=32, x2=60, y2=51, net=2),
            _wire(10, x=70, y=32, x2=66, y2=32, net=3),
            _wire(11, x=66, y=32, x2=66, y2=51, net=3),
            _wire(12, x=48, y=153, x2=48, y2=180, net=4),
            _wire(13, x=54, y=153, x2=54, y2=140, net=5),
            # Seal-in ladder rung: +24V -> (START OR Q1) -> STOP(NC) -> Q1 -> 0V
            _component(14, "3008", label="-X", extra="#########", x=160, y=50, bx=-12, by=-9, w=6, h=3),
            _component(15, "10050", label="I1", extra="#########", x=180, y=50, bx=-3, by=-9, w=15, h=9),
            _component(16, "10050", label="Q1", extra="#########", x=180, y=70, bx=-3, by=-9, w=15, h=9),
            _component(17, "10051", label="I2", extra="#########", x=220, y=50, bx=-3, by=-9, w=15, h=9),
            _component(18, "10060", label="Q1", extra="#########", x=260, y=50, bx=-3, by=-9, w=15, h=9),
            _component(19, "3009", label="-X", extra="#########", x=284, y=50, bx=-12, by=-9, w=6, h=3),
            _wire(20, x=160, y=50, x2=180, y2=50, net=10),
            _wire(21, x=160, y=50, x2=160, y2=70, net=10),
            _wire(22, x=160, y=70, x2=180, y2=70, net=10),
            _wire(23, x=192, y=50, x2=206, y2=50, net=11),
            _wire(24, x=192, y=70, x2=206, y2=70, net=11),
            _wire(25, x=206, y=50, x2=206, y2=70, net=11),
            _wire(26, x=206, y=50, x2=220, y2=50, net=11),
            _wire(27, x=232, y=50, x2=260, y2=50, net=12),
            _wire(28, x=272, y=50, x2=284, y2=50, net=13),
        ],
        width=340,
        height=220,
        title="DEMO LATCH LOGO",
    )


def build_demo_two_cylinder_ab() -> str:
    """Synthetic two-cylinder pneumatic sequence station (A+ B+ A- B-)."""
    return _build_stream(
        [
            _component(1, "3008", label="-X", extra="#########", x=20, y=20, bx=-12, by=-9, w=6, h=3),
            _component(2, "8000", label="CYCLE", extra="##13#14######", x=40, y=20, bx=-18, by=-3, w=6, h=15),
            _component(3, "8012", label="-a0", extra="##13#14######", x=65, y=20, bx=-18, by=-3, w=6, h=15),
            _component(4, "8012", label="-a1", extra="##13#14######", x=90, y=20, bx=-18, by=-3, w=6, h=15),
            _component(5, "8012", label="-b0", extra="##13#14######", x=115, y=20, bx=-18, by=-3, w=6, h=15),
            _component(6, "8012", label="-b1", extra="##13#14######", x=140, y=20, bx=-18, by=-3, w=6, h=15),
            _cylinder(
                7, "10501", label="-A", extra="##50#50#-a0##-a1#-a0##-a1#ev1",
                x=200, y=60, bx=-18, by=-9, w=69, h=57, tail="ev2",
            ),
            _cylinder(
                8, "10501", label="-B", extra="##50#50#-b0##-b1#-b0##-b1#ev3",
                x=300, y=60, bx=-18, by=-9, w=69, h=57, tail="ev4",
            ),
            _component(9, "9003", label="ev1", extra="##A1#A2######", x=40, y=160, bx=-15, by=-3, w=9, h=15),
            _component(10, "9003", label="ev2", extra="##A1#A2######", x=70, y=160, bx=-15, by=-3, w=9, h=15),
            _component(11, "9003", label="ev3", extra="##A1#A2######", x=100, y=160, bx=-15, by=-3, w=9, h=15),
            _component(12, "9003", label="ev4", extra="##A1#A2######", x=130, y=160, bx=-15, by=-3, w=9, h=15),
            # Four simple ladder rungs driving ev1..ev4
            _component(13, "3008", label="-X", extra="#########", x=190, y=140, bx=-12, by=-9, w=6, h=3),
            _component(14, "10050", label="CYCLE", extra="#########", x=210, y=140, bx=-3, by=-9, w=15, h=9),
            _component(15, "10050", label="-a0", extra="#########", x=240, y=140, bx=-3, by=-9, w=15, h=9),
            _component(16, "10060", label="ev1", extra="#########", x=280, y=140, bx=-3, by=-9, w=15, h=9),
            _component(17, "3009", label="-X", extra="#########", x=304, y=140, bx=-12, by=-9, w=6, h=3),
            _wire(18, x=190, y=140, x2=210, y2=140, net=1),
            _wire(19, x=222, y=140, x2=240, y2=140, net=2),
            _wire(20, x=252, y=140, x2=280, y2=140, net=3),
            _wire(21, x=292, y=140, x2=304, y2=140, net=4),
            _component(22, "3008", label="-X", extra="#########", x=190, y=165, bx=-12, by=-9, w=6, h=3),
            _component(23, "10050", label="-a1", extra="#########", x=210, y=165, bx=-3, by=-9, w=15, h=9),
            _component(24, "10060", label="ev3", extra="#########", x=280, y=165, bx=-3, by=-9, w=15, h=9),
            _component(25, "3009", label="-X", extra="#########", x=304, y=165, bx=-12, by=-9, w=6, h=3),
            _wire(26, x=190, y=165, x2=210, y2=165, net=5),
            _wire(27, x=222, y=165, x2=280, y2=165, net=6),
            _wire(28, x=292, y=165, x2=304, y2=165, net=7),
            _component(29, "3008", label="-X", extra="#########", x=190, y=190, bx=-12, by=-9, w=6, h=3),
            _component(30, "10050", label="-b1", extra="#########", x=210, y=190, bx=-3, by=-9, w=15, h=9),
            _component(31, "10060", label="ev2", extra="#########", x=280, y=190, bx=-3, by=-9, w=15, h=9),
            _component(32, "3009", label="-X", extra="#########", x=304, y=190, bx=-12, by=-9, w=6, h=3),
            _wire(33, x=190, y=190, x2=210, y2=190, net=8),
            _wire(34, x=222, y=190, x2=280, y2=190, net=9),
            _wire(35, x=292, y=190, x2=304, y2=190, net=10),
            _component(36, "3008", label="-X", extra="#########", x=190, y=215, bx=-12, by=-9, w=6, h=3),
            _component(37, "10050", label="-a0", extra="#########", x=210, y=215, bx=-3, by=-9, w=15, h=9),
            _component(38, "10050", label="-b1", extra="#########", x=240, y=215, bx=-3, by=-9, w=15, h=9),
            _component(39, "10060", label="ev4", extra="#########", x=280, y=215, bx=-3, by=-9, w=15, h=9),
            _component(40, "3009", label="-X", extra="#########", x=304, y=215, bx=-12, by=-9, w=6, h=3),
            _wire(41, x=190, y=215, x2=210, y2=215, net=11),
            _wire(42, x=222, y=215, x2=240, y2=215, net=12),
            _wire(43, x=252, y=215, x2=280, y2=215, net=13),
            _wire(44, x=292, y=215, x2=304, y2=215, net=14),
        ],
        width=400,
        height=240,
        title="DEMO TWO CYLINDER AB",
    )


DEMOS = [
    ("Demo_Latch_LOGO.cad", "demo_latch_logo.html", "Latch + LOGO! PLC", build_demo_latch_logo),
    (
        "Demo_Two_Cylinder_AB.cad",
        "demo_two_cylinder_ab.html",
        "Two-Cylinder A/B Sequence",
        build_demo_two_cylinder_ab,
    ),
]


def _render_shell(demos_meta: list[dict[str, str]]) -> str:
    options = "\n".join(
        f'<option value="demos/{html_mod.escape(d["file"])}"'
        f'{" selected" if index == 0 else ""}>'
        f'{html_mod.escape(d["label"])} ({html_mod.escape(d["source"])})</option>'
        for index, d in enumerate(demos_meta)
    )
    first_src = f"demos/{demos_meta[0]['file']}"
    # Cache-busting: every demo iframe load carries the package version so a
    # new release can never be served from a stale browser/proxy cache.
    first_embed_src = f"{first_src}?embed=1&v={__version__}"
    version = html_mod.escape(__version__)
    meta_json = json.dumps(demos_meta, ensure_ascii=False).replace("<", "\\u003c")
    wheel_url = f"./wheels/open_cimu-{__version__}-py3-none-any.whl?v={__version__}"
    py_bootstrap = json.dumps(
        "import os, sys, zipfile\n"
        "zipfile.ZipFile('/tmp/open_cimu.whl').extractall('/tmp/pylibs')\n"
        "sys.path.insert(0, '/tmp/pylibs')\n"
        "from open_cimu.analysis import analyze_streams\n"
        "from open_cimu.detector import find_cad_streams\n"
        "from open_cimu.render_html import render_dossier_html\n"
        "def _cimu_report(path, display):\n"
        "    streams = find_cad_streams(path)\n"
        "    return render_dossier_html(analyze_streams(streams), display)\n"
    )

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline' 'wasm-unsafe-eval' https://cdn.jsdelivr.net; connect-src 'self' https://cdn.jsdelivr.net; frame-src 'self' blob:; img-src data:;">
<title>open-cimu v{version} — Offline CADe_SIMU Inspector</title>
<style>
:root, [data-theme="light"] {{
  --bg-canvas:#ECEEF2; --bg-surface:#F7F8FA; --bg-elevated:#FFFFFF;
  --ink-primary:#1E242B; --ink-secondary:#525D6B; --border:#CFD5DE;
  --accent-info:#0369A1; --accent-active:#2563EB;
}}
[data-theme="dark"] {{
  --bg-canvas:#1C2026; --bg-surface:#252B33; --bg-elevated:#2D3540;
  --ink-primary:#E2E6EC; --ink-secondary:#98A2B3; --border:#38414D;
  --accent-info:#38BDF8; --accent-active:#2563EB;
}}
* {{ box-sizing:border-box; }}
html, body {{ margin:0; padding:0; height:100%; background:var(--bg-canvas);
  color:var(--ink-primary); font-family:"Segoe UI",system-ui,-apple-system,Arial,sans-serif;
  font-size:14px; line-height:1.4; }}
body {{ display:flex; flex-direction:column; }}
.shell-header {{ display:flex; align-items:center; justify-content:space-between; gap:12px;
  height:49px; padding:0 14px; background:var(--bg-surface);
  border-bottom:1px solid var(--border); flex-wrap:nowrap; overflow-x:auto; }}
.hdr-left, .hdr-right {{ display:flex; align-items:center; gap:8px; flex-wrap:nowrap; flex-shrink:0; }}
.brand {{ font-size:16px; font-weight:700; letter-spacing:-0.01em; }}
.ver-badge {{ font-size:11px; font-weight:700; padding:2px 7px; border-radius:4px;
  background:#2563EB; color:#FFFFFF; }}
.hdr-link {{ font-size:12px; font-weight:600; color:var(--ink-secondary);
  text-decoration:none; padding:4px 8px; border-radius:4px; border:1px solid transparent; }}
.hdr-link:hover {{ color:var(--ink-primary); border-color:var(--border); }}
.privacy-pill {{ font-size:12px; font-weight:600; padding:3px 10px; border-radius:4px;
  box-shadow:none; background:#E0F2FE; color:#0369A1; border:1px solid #7DD3FC; white-space:nowrap; }}
[data-theme="dark"] .privacy-pill {{ background:#172554; color:#93C5FD; border-color:#1D4ED8; }}
button {{ font-family:inherit; font-size:12px; font-weight:600; padding:4px 9px;
  border-radius:4px; border:1px solid var(--border); background:var(--bg-elevated);
  color:var(--ink-primary); cursor:pointer; white-space:nowrap; }}
button:hover {{ border-color:#2563EB; }}
button:focus-visible {{ outline:2px solid #2563EB; outline-offset:1px; }}
.seg {{ display:inline-flex; border:1px solid var(--border); border-radius:4px; overflow:hidden; }}
.seg button {{ border:0; border-radius:0; }}
.seg button.active {{ background:#2563EB; color:#FFFFFF; }}
.utility-bar {{ display:flex; align-items:center; gap:12px; min-height:44px;
  padding:6px 14px; background:var(--bg-surface); border-bottom:1px solid var(--border);
  flex-wrap:wrap; }}
.demo-group {{ display:flex; align-items:center; gap:8px; flex-shrink:0; }}
.shell-label {{ font-size:11px; font-weight:700; text-transform:uppercase;
  letter-spacing:0.04em; color:var(--ink-secondary); white-space:nowrap; }}
.shell-select {{ height:28px; padding:0 26px 0 10px; font-family:inherit; font-size:12px;
  font-weight:600; border-radius:4px; border:1px solid var(--border);
  background-color:var(--bg-elevated); color:var(--ink-primary); cursor:pointer; }}
.shell-select:hover {{ border-color:#2563EB; }}
.shell-select:focus-visible {{ outline:2px solid #2563EB; }}
.shell-select:disabled {{ opacity:0.45; cursor:default; }}
.drop-zone {{ flex:1; min-width:240px; font-size:12px; font-weight:600; color:var(--ink-secondary);
  border:1px dashed var(--border); border-radius:4px; background:var(--bg-elevated);
  padding:6px 12px; text-align:center; white-space:nowrap; overflow:hidden;
  text-overflow:ellipsis; cursor:pointer; }}
.drop-zone:hover {{ border-color:#2563EB; color:var(--ink-primary); }}
.drop-zone:focus-visible {{ outline:2px solid #2563EB; outline-offset:1px; }}
.drop-zone.dragover {{ border-color:#2563EB; color:var(--ink-primary); background:#EFF6FF; }}
[data-theme="dark"] .drop-zone.dragover {{ background:#172554; }}
.shell-select-export:not(:disabled) {{ background-color:#2563EB; border-color:#2563EB; color:#FFFFFF; }}
.shell-select-export:not(:disabled):hover {{ background-color:#1D4ED8; border-color:#1D4ED8; }}
.shell-select-export option {{ background-color:var(--bg-elevated); color:var(--ink-primary); }}
.viewer {{ flex:1; width:100%; border:0; background:var(--bg-canvas); display:block; margin:0; border-radius:0; }}
</style>
</head>
<body>
<header class="shell-header">
  <div class="hdr-left">
    <span class="brand">open-cimu</span>
    <span class="privacy-pill" data-en="Local-only \u00b7 Zero upload" data-es="Solo local \u00b7 Sin subidas">Local-only · Zero upload</span>
    <a class="hdr-link" href="https://github.com/siegzeon0079/open-cimu" target="_blank" rel="noopener noreferrer">GitHub</a>
  </div>
  <div class="hdr-right">
    <div class="seg" role="group" aria-label="Layout">
      <button id="layout-classic" class="active" data-en="Classic" data-es="Cl\u00e1sico">Classic</button><button id="layout-compact" data-en="Compact" data-es="Compacto">Compact</button>
    </div>
    <div class="seg" role="group" aria-label="Language">
      <button id="lang-en" class="active">EN</button><button id="lang-es">ES</button>
    </div>
    <button id="theme-toggle" data-en="Toggle Theme" data-es="Cambiar tema">Toggle Theme</button>
  </div>
</header>
<div class="utility-bar">
  <div class="demo-group">
    <label class="shell-label" for="demo-select" data-en="DEMOS" data-es="DEMOS">DEMOS</label>
    <select id="demo-select" class="shell-select" aria-label="Synthetic demo selector">
      <option value="" disabled data-en="Built-in demo\u2026" data-es="Demo integrada\u2026">Built-in demo\u2026</option>
      {options}
    </select>
  </div>
  <label class="drop-zone" id="drop-zone" for="file-input" tabindex="0" role="button" aria-label="Local CADe_SIMU file drop zone">Drop a .cad, extensionless CADe_SIMU*, or .zip archive here, or click to select</label>
  <input id="file-input" type="file" hidden>
  <select id="export-select" class="shell-select shell-select-export" aria-label="Export artifacts">
    <option value="" selected disabled data-en="Export\u2026" data-es="Exportar\u2026">Export…</option>
    <option value="dossier.html">dossier.html</option>
    <option value="project.json">project.json</option>
    <option value="bom.csv">bom.csv</option>
    <option value="bom_grouped.csv">bom_grouped.csv</option>
    <option value="plc_io.csv">plc_io.csv</option>
    <option value="xref.csv">xref.csv</option>
    <option value="sequence.csv">sequence.csv</option>
    <option value="logic.st">logic.st</option>
    <option value="plcopen.xml">plcopen.xml</option>
    <option value="standalone" data-en="Open standalone" data-es="Abrir aparte">Open standalone</option>
  </select>
</div>
<iframe id="viewer" class="viewer" src="{first_embed_src}" title="open-cimu synthetic demo dossier"></iframe>
<script type="application/json" id="demo-meta">{meta_json}</script>
<script>
(function () {{
  "use strict";
  var select = document.getElementById("demo-select");
  var exportSelect = document.getElementById("export-select");
  var viewer = document.getElementById("viewer");
  var dropZone = document.getElementById("drop-zone");
  var fileInput = document.getElementById("file-input");
  var VERSION = "{version}";
  var WHEEL_URL = "{wheel_url}";
  var PYODIDE_JS = "https://cdn.jsdelivr.net/pyodide/v0.27.3/full/pyodide.js";
  var PYODIDE_INDEX = PYODIDE_JS.slice(0, PYODIDE_JS.lastIndexOf("/") + 1);
  var IDLE_EN = "Drop a .cad, extensionless CADe_SIMU*, or .zip archive here, or click to select";
  var IDLE_ES = "Suelta un archivo .cad, CADe_SIMU* sin extensi\u00f3n o .zip " +
                "aqu\u00ed, o haz clic para seleccionar";
  var currentSrc = "{first_src}";
  var root = document.documentElement;
  var lang = "en";
  var statusKind = "idle";
  var statusDetail = "";
  var runtimePromise = null;
  var blobUrl = null;
  var loadSeq = 0;

  function currentTheme() {{
    return root.dataset.theme === "dark" ? "dark" : "light";
  }}

  function syncThemeToIframe(theme) {{
    if (viewer.contentWindow) {{
      viewer.contentWindow.postMessage({{type: "open-cimu-theme", theme: theme}}, "*");
    }}
  }}

  function syncLangToIframe(newLang) {{
    if (viewer.contentWindow) {{
      viewer.contentWindow.postMessage({{type: "open-cimu-lang", lang: newLang}}, "*");
    }}
  }}

  function currentLayout() {{
    return document.documentElement.dataset.layout === "compact" ? "compact" : "classic";
  }}

  function syncLayoutToIframe(layout) {{
    if (viewer.contentWindow) {{
      viewer.contentWindow.postMessage({{type: "open-cimu-layout", layout: layout}}, "*");
    }}
  }}

  viewer.addEventListener("load", function () {{
    syncThemeToIframe(currentTheme());
    syncLangToIframe(lang);
    syncLayoutToIframe(currentLayout());
  }});

  function statusText() {{
    if (statusKind === "loading") {{
      return lang === "es" ? "Cargando el runtime de Python\u2026" : "Loading Python runtime\u2026";
    }}
    if (statusKind === "parsing") {{
      return (lang === "es" ? "Analizando " : "Parsing ") + statusDetail + "\u2026";
    }}
    if (statusKind === "loaded") {{
      return (lang === "es" ? "Cargado " : "Loaded ") + statusDetail;
    }}
    if (statusKind === "error") {{
      return statusDetail;
    }}
    return lang === "es" ? IDLE_ES : IDLE_EN;
  }}

  function renderStatus() {{
    dropZone.textContent = statusText();
  }}

  function setStatus(kind, detail) {{
    statusKind = kind;
    statusDetail = detail || "";
    renderStatus();
  }}

  function revokeBlob() {{
    if (blobUrl) {{
      URL.revokeObjectURL(blobUrl);
      blobUrl = null;
    }}
  }}

  function showDemo(src) {{
    loadSeq += 1;
    revokeBlob();
    currentSrc = src;
    viewer.src = src + "?embed=1&v=" + VERSION;
  }}

  select.addEventListener("change", function () {{
    if (!select.value) return;
    setStatus("idle");
    showDemo(select.value);
  }});

  exportSelect.addEventListener("change", function () {{
    var fmt = exportSelect.value;
    exportSelect.value = "";
    if (!fmt) return;
    if (fmt === "standalone") {{
      window.open(currentSrc, "_blank", "noopener,noreferrer");
      return;
    }}
    if (viewer.contentWindow) {{
      viewer.contentWindow.postMessage({{type: "open-cimu-export", format: fmt}}, "*");
    }}
  }});

  /* Lazy Pyodide loader: zero CDN requests until a file is actually dropped.
     The bundled wheel is fetched from this same site and unpacked into /tmp on
     the Pyodide filesystem — pure stdlib, no external build tools or index. */
  function loadRuntime() {{
    if (runtimePromise) return runtimePromise;
    runtimePromise = new Promise(function (resolve, reject) {{
      var script = document.createElement("script");
      script.src = PYODIDE_JS;
      script.async = true;
      script.onload = function () {{
        if (typeof window.loadPyodide !== "function") {{
          reject(new Error("Pyodide loader not found in the CDN response"));
          return;
        }}
        window.loadPyodide({{ indexURL: PYODIDE_INDEX }}).then(resolve, reject);
      }};
      script.onerror = function () {{
        reject(new Error("Could not load the Python runtime from the CDN"));
      }};
      document.head.appendChild(script);
    }}).then(function (py) {{
      return fetch(WHEEL_URL).then(function (resp) {{
        if (!resp.ok) {{
          throw new Error("Could not fetch the bundled open-cimu wheel (HTTP " + resp.status + ")");
        }}
        return resp.arrayBuffer();
      }}).then(function (bytes) {{
        py.FS.writeFile("/tmp/open_cimu.whl", new Uint8Array(bytes));
        return py.runPythonAsync(
          {py_bootstrap}
        ).then(function () {{
          return py;
        }});
      }});
    }});
    runtimePromise.catch(function () {{
      runtimePromise = null;  /* a later drop may retry the runtime load */
    }});
    return runtimePromise;
  }}

  function baseName(name) {{
    var text = String(name);
    var cut = Math.max(text.lastIndexOf("/"), text.lastIndexOf("\\\\"));
    var base = cut === -1 ? text : text.slice(cut + 1);
    return base || "upload.cad";
  }}

  function handleFile(file) {{
    var seq = ++loadSeq;
    var name = baseName(file.name);
    setStatus(runtimePromise ? "parsing" : "loading", name);
    loadRuntime().then(function (py) {{
      if (seq !== loadSeq) return null;
      setStatus("parsing", name);
      return file.arrayBuffer().then(function (bytes) {{
        if (seq !== loadSeq) return null;
        var path = "/tmp/" + name;
        py.FS.writeFile(path, new Uint8Array(bytes));
        try {{
          py.globals.set("_cimu_path", path);
          py.globals.set("_cimu_display", name);
          return py.runPython("_cimu_report(_cimu_path, _cimu_display)");
        }} finally {{
          py.FS.unlink(path);
        }}
      }});
    }}).then(function (html) {{
      if (seq !== loadSeq || html === null) return;
      revokeBlob();
      blobUrl = URL.createObjectURL(new Blob([html], {{ type: "text/html" }}));
      currentSrc = blobUrl;
      select.value = "";
      viewer.src = blobUrl;
      setStatus("loaded", name);
    }}).catch(function (err) {{
      if (seq !== loadSeq) return;
      var message = err && err.message ? String(err.message) : String(err);
      setStatus("error", message);
    }});
  }}

  ["dragenter", "dragover"].forEach(function (type) {{
    dropZone.addEventListener(type, function (e) {{
      e.preventDefault();
      dropZone.classList.add("dragover");
    }});
  }});
  ["dragleave", "drop"].forEach(function (type) {{
    dropZone.addEventListener(type, function (e) {{
      e.preventDefault();
      dropZone.classList.remove("dragover");
    }});
  }});
  dropZone.addEventListener("drop", function (e) {{
    var files = e.dataTransfer && e.dataTransfer.files;
    if (files && files.length) handleFile(files[0]);
  }});
  dropZone.addEventListener("keydown", function (e) {{
    if (e.key === "Enter" || e.key === " ") {{
      e.preventDefault();
      fileInput.click();
    }}
  }});
  fileInput.addEventListener("change", function () {{
    if (fileInput.files && fileInput.files.length) handleFile(fileInput.files[0]);
    fileInput.value = "";  /* re-selecting the same file must re-trigger */
  }});
  /* Never let a missed drop navigate the whole page away to the file. */
  window.addEventListener("dragover", function (e) {{ e.preventDefault(); }}, true);
  window.addEventListener("drop", function (e) {{ e.preventDefault(); }}, true);

  function setTheme(theme) {{
    var normalized = theme === "dark" ? "dark" : "light";
    root.dataset.theme = normalized;
    try {{ localStorage.setItem("cimu-theme", normalized); }} catch (e) {{ /* ignore */ }}
    syncThemeToIframe(normalized);
  }}
  var savedTheme = null;
  try {{ savedTheme = localStorage.getItem("cimu-theme"); }} catch (e) {{ /* ignore */ }}
  setTheme(savedTheme === "dark" ? "dark" : "light");
  document.getElementById("theme-toggle").addEventListener("click", function () {{
    setTheme(currentTheme() === "dark" ? "light" : "dark");
  }});

  function setLayout(layout) {{
    var normalized = layout === "compact" ? "compact" : "classic";
    document.documentElement.dataset.layout = normalized;
    document.getElementById("layout-classic").classList.toggle("active", normalized === "classic");
    document.getElementById("layout-compact").classList.toggle("active", normalized === "compact");
    try {{ localStorage.setItem("cimu-layout", normalized); }} catch (e) {{ /* ignore */ }}
    syncLayoutToIframe(normalized);
  }}
  var savedLayout = null;
  try {{ savedLayout = localStorage.getItem("cimu-layout"); }} catch (e) {{ /* ignore */ }}
  setLayout(savedLayout === "compact" ? "compact" : "classic");
  document.getElementById("layout-classic").addEventListener("click", function () {{ setLayout("classic"); }});
  document.getElementById("layout-compact").addEventListener("click", function () {{ setLayout("compact"); }});

  function setLang(newLang) {{
    lang = newLang === "es" ? "es" : "en";
    document.querySelectorAll("[data-en]").forEach(function (node) {{
      node.textContent = lang === "es" ? node.dataset.es : node.dataset.en;
    }});
    document.documentElement.lang = lang;
    document.getElementById("lang-en").classList.toggle("active", lang === "en");
    document.getElementById("lang-es").classList.toggle("active", lang === "es");
    try {{ localStorage.setItem("cimu-lang", lang); }} catch (e) {{ /* ignore */ }}
    renderStatus();
    syncLangToIframe(lang);
  }}
  var savedLang = null;
  try {{ savedLang = localStorage.getItem("cimu-lang"); }} catch (e) {{ /* ignore */ }}
  setLang(savedLang === "es" ? "es" : "en");
  document.getElementById("lang-en").addEventListener("click", function () {{ setLang("en"); }});
  document.getElementById("lang-es").addEventListener("click", function () {{ setLang("es"); }});
  /* Sync immediately on wiring too, in case the iframe loaded from cache
     before the load listener was attached. */
  syncThemeToIframe(currentTheme());
  syncLangToIframe(lang);
  syncLayoutToIframe(currentLayout());
}})();
</script>
</body>
</html>
"""


def build_wheel(out_dir: Path) -> Path:
    """Build `wheels/open_cimu-<version>-py3-none-any.whl` with stdlib only.

    Packages ``src/open_cimu/**/*.py`` (plus ``assets/*.css`` / ``assets/*.js``)
    and a valid ``*.dist-info`` (``METADATA``, ``WHEEL``, ``RECORD`` with
    SHA-256 digests). Zero external build tools are required, so CI and local
    runs always succeed; the wheel is what the lazy Pyodide drop zone unpacks
    into its in-browser filesystem.
    """
    dist = f"open_cimu-{__version__}"
    wheels_dir = out_dir / "wheels"
    wheels_dir.mkdir(parents=True, exist_ok=True)
    wheel_path = wheels_dir / f"{dist}-py3-none-any.whl"

    package_root = SRC / "open_cimu"
    entries: list[tuple[str, bytes]] = []
    for p in sorted(package_root.rglob("*.py")):
        if "__pycache__" in p.parts:
            continue
        entries.append((f"open_cimu/{p.relative_to(package_root).as_posix()}", p.read_bytes()))
    for pattern in ("*.css", "*.js"):
        for p in sorted((package_root / "assets").glob(pattern)):
            entries.append((f"open_cimu/assets/{p.name}", p.read_bytes()))

    metadata = (
        "Metadata-Version: 2.1\n"
        "Name: open-cimu\n"
        f"Version: {__version__}\n"
        "Summary: Pure-Python offline inspector & ISA-101 visualizer for "
        "CADe_SIMU (.cad / extensionless) schematics and PLC projects\n"
        "License: MIT\n"
        "Requires-Python: >=3.11\n"
    )
    wheel_meta = (
        "Wheel-Version: 1.0\n"
        "Generator: open-cimu (scripts/build_pages.py)\n"
        "Root-Is-Purelib: true\n"
        "Tag: py3-none-any\n"
    )
    entries.append((f"{dist}.dist-info/METADATA", metadata.encode("utf-8")))
    entries.append((f"{dist}.dist-info/WHEEL", wheel_meta.encode("utf-8")))

    record_rows = []
    for arcname, data in entries:
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=")
        record_rows.append(f"{arcname},sha256={digest.decode('ascii')},{len(data)}")
    record_rows.append(f"{dist}.dist-info/RECORD,,")
    entries.append((f"{dist}.dist-info/RECORD", ("\n".join(record_rows) + "\n").encode("utf-8")))

    with zipfile.ZipFile(wheel_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for arcname, data in entries:
            info = zipfile.ZipInfo(arcname, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, data)
    return wheel_path


def build_site(out_dir: Path) -> list[Path]:
    """Generate `.nojekyll`, demo dossiers, `index.html`, and the wheel."""
    demos_dir = out_dir / "demos"
    demos_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    nojekyll = out_dir / ".nojekyll"
    nojekyll.write_text("", encoding="utf-8")
    written.append(nojekyll)

    demos_meta: list[dict[str, str]] = []
    for source_name, filename, label, builder in DEMOS:
        stream = builder()
        dossier = analyze_dossier(parse_stream(source_name, stream))
        html_text = render_dossier_html([dossier], source_name)
        dest = demos_dir / filename
        dest.write_text(html_text, encoding="utf-8")
        written.append(dest)
        demos_meta.append({"source": source_name, "file": filename, "label": label})

    index_path = out_dir / "index.html"
    index_path.write_text(_render_shell(demos_meta), encoding="utf-8")
    written.append(index_path)

    written.append(build_wheel(out_dir))
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the open-cimu GitHub Pages site.")
    parser.add_argument("--out", default="site", help="output directory (default: site)")
    args = parser.parse_args(argv)
    written = build_site(Path(args.out))
    print(f"built {len(written)} files in {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
