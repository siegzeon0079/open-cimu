# Architecture Overview

`open-cimu` is a pure-Python, offline CADe_SIMU inspector. The codebase keeps
file detection, parsing, topology, analysis, presentation, and export in
separate modules. This document maps the current implementation; it is not a
runtime PLC design specification.

## End-to-End Data Flow

```text
CLI path
  -> detector.find_cad_streams
  -> parser_cad.parse_stream
  -> netlist.extract_netlist
  -> analysis.analyze_dossier
       -> logic_solver.solve_rungs
       -> plc_xref.build_xrefs
       -> pneumatic_seq.extract_pneumatic_sequence
       -> lint / BOM / label cross-reference
  -> render_svg / logic_svg / render_html or export
```

### Detection and Parsing

[`detector.py`](../src/open_cimu/detector.py) accepts `.cad` and extensionless
files whose bytes start with `CADe_SIMU`. ZIP wrappers are traversed in memory;
eligible members are magic-checked and sorted deterministically. Each detected
stream carries its source/member provenance.

[`parser_cad.py`](../src/open_cimu/parser_cad.py) decodes the single-line
CP1252 stream, splits record runs at the first trailer separator, applies the
variable-length tokenizer, and constructs `CadComponent`, `CadWire`, and
`CadSheet` values. It also emits parse findings for malformed records,
unmapped codes, duplicate record IDs, and missing/invalid trailer data.
`parser_cad.py` remains the compatibility facade; its verified type catalog
and record parsing helpers live in
[`parser_cad_catalog.py`](../src/open_cimu/parser_cad_catalog.py) and
[`parser_cad_records.py`](../src/open_cimu/parser_cad_records.py).

### Geometry and Netlist

[`netlist.py`](../src/open_cimu/netlist.py) builds an electrical graph with
union-find over wire endpoints, endpoint-on-segment connections, explicit
junctions, verified component pins, and coincident pin-to-pin contacts.
Declared `net1`/`net2` IDs are secondary cross-checks, not the geometry
authority. Component pin maps are keyed by type code and offsets relative to
the component anchor; the tables are in
[`netlist_pins.py`](../src/open_cimu/netlist_pins.py), re-exported by the
netlist facade.

Each parsed record receives a unique sequential `idx`. File `rec_id` values
can repeat, so net pins, wire references, and cross-reference records use
`idx`. Pneumatic cylinders have no electrical pins and join the analysis graph
through tag fields instead.

### Analysis

[`analysis.py`](../src/open_cimu/analysis.py) is the orchestration layer:

- `logic_solver.solve_rungs` backtracks from supported output coils over
  contacts, supported FBD gates, and TON `10066`, producing deterministic
  Boolean/ST expressions or marking a rung unsolved.
- `plc_xref.build_xrefs` maps PLC terminals to wired field devices and builds
  cylinder/solenoid/limit-switch cross-references.
- `pneumatic_seq.extract_pneumatic_sequence` evaluates the supported Boolean
  subset under bounded scan/step limits and reports motion steps/cycles. It is
  an analysis summary, not a PLC runtime.
- The same orchestration attaches lint findings, BOM groups, and label
  cross-reference data.

For multi-stream ZIP input, `analyze_streams` parses each stream independently,
prefixes named nets with `S1:`, `S2:`, etc., then analyzes each sheet. Rail
semantics remain unprefixed for rung solving. Results preserve the sheet
boundary while the HTML dossier and exports can present the bundle together.

## Core Models

[`model.py`](../src/open_cimu/model.py) re-exports the plain data objects
passed between layers, with core CAD values, analysis values, and project
assembly in [`model_core.py`](../src/open_cimu/model_core.py),
[`model_analysis.py`](../src/open_cimu/model_analysis.py), and
[`model_project.py`](../src/open_cimu/model_project.py):

- `CadComponent`, `CadWire`, `CadNet`, and `CadSheet` hold parsed source and
  geometry.
- `RungEquation`, `PlcIoChannel`, `PneumaticLink`, and `PneumaticSequence`
  hold analysis results.
- `LintFinding`, `LabelXref`, and `BomGroup` hold diagnostics and summaries.
- `ProjectDossier` owns the assembled per-sheet data and JSON conversion.

The intended direction is detection -> parsing -> netlist -> analysis ->
render/export. Rendering and CLI code should consume analyzed models rather
than add parsing or lint rules.

## CLI and Export

[`cli.py`](../src/open_cimu/cli.py) exposes the `open-cimu` entry point and
`python -m open_cimu`. `inspect` prints a summary or JSON; `report` writes a
standalone HTML dossier and optional JSON, CSV, label cross-reference CSV, or
PLCopen XML. [`export.py`](../src/open_cimu/export.py) and
[`plcopen_xml.py`](../src/open_cimu/plcopen_xml.py) own serialization.

## SVG and Self-Contained HTML

[`render_svg.py`](../src/open_cimu/render_svg.py) renders whole-sheet
schematics; [`logic_svg.py`](../src/open_cimu/logic_svg.py) lowers solved rung
expressions to LAD/FBD SVG. [`render_html.py`](../src/open_cimu/render_html.py)
assembles those views, inline CSS/JavaScript, and JSON payloads into a
self-contained dossier.

The Python renderers use cohesive helpers: `render_svg.py` delegates common
and component emission to `render_svg_common.py` and
`render_svg_components.py`; the logic SVG facade delegates to
`logic_svg_common.py`, `logic_svg_expr.py`, `logic_svg_lad.py`, and
`logic_svg_fbd.py`. IEC and automation SVG component families are separated
into the `svg_iec_*` and `svg_automation_*` modules. Lint rule groups and
pneumatic expression evaluation are similarly isolated in
`lint_context.py`, `lint_logic_rules.py`, `lint_structure_rules.py`, and
`pneumatic_expr.py`, with existing public modules retaining compatibility
imports.

The dossier browser assets live in
[`src/open_cimu/assets/`](../src/open_cimu/assets/). `render_html.py`
concatenates `dossier_state.js`, `dossier_views.js`, `dossier_exports.js`,
and `dossier_interactions.js` in that order into the single inline runtime;
the generated HTML remains self-contained and offline. HTML is generated with
escaping, JSON payloads escape `<`, and the dossier carries a CSP meta policy.
The browser is presentation and export UI; Python analysis remains the source
of the computed dossier.

## GitHub Pages and Pyodide Wheel

[`scripts/build_pages.py`](../scripts/build_pages.py) creates synthetic demo
dossiers from [`scripts/pages_demos.py`](../scripts/pages_demos.py), templates
the Pages shell from [`web/index.html`](../web/index.html),
and writes the local styles and script from
[`web/styles/pages.css`](../web/styles/pages.css) and
[`web/js/pages.js`](../web/js/pages.js). The shell keeps its restrictive CSP,
lazy Pyodide bootstrap, local wheel, prebuilt demos, guarded asynchronous loads,
and Pyodide filesystem cleanup. The builder also creates a pure-Python wheel
containing all package modules and dossier assets for local browser analysis.
The Pages workflow builds `site/`, uploads it as an artifact, then deploys only
after the build job succeeds.

### Blob-Iframe CSP, Embed Sync, and Browser Gate

Local Pyodide reports are loaded in a `blob:` iframe. Chromium applies the
parent Pages CSP to that iframe, so keep `'unsafe-inline'` in the shell's
`script-src` alongside `'self'` and `'wasm-unsafe-eval'`; removing it blocks
the report's inline runtime, blanking the schematic and disabling exports and
live state sync even while same-origin demos still work. The exact policy is
guarded in [`tests/test_pages.py`](../tests/test_pages.py).

The Pages shell marks local report HTML with `data-embed="1"` and injects its
current theme, layout, and language before navigation, then syncs them again
on iframe load. Standalone dossiers also detect `window.self !== window.top`;
embedded mode hides duplicate header controls and one-sheet selectors.

Static lint, tests, and site builds cannot detect Blob CSP inheritance or
iframe message timing. Changes to `web/`, `scripts/build_pages.py`, or
`src/open_cimu/assets/dossier*.js` require a 1280x800 headless Chromium run
covering built-in demos, a real local `.cad` Pyodide upload, Dark/Compact/ES
and Light/EN/Classic reset, export download, and zero console errors, page
errors, CSP violations, failed requests, or 4xx/5xx responses.

## Extension Points

- Add a verified code description to `parser_cad.TYPE_CATALOG`; add exact
  electrical pins in `netlist.PIN_OFFSETS` or `PLC_PIN_MAPS` only when verified.
- Add solver support by registering a pin-aware driver in
  `logic_solver.DRIVER_HANDLERS`; do not change graph traversal for each block.
- Add lint rules as independent functions in `lint.LINT_RULES`.
- A future simulator panel can mount beside the dossier tabs; no simulator
  runtime is included while C3.3 remains HELD.
- Keep new work in the layer that owns it: parser, netlist, analysis, model,
  renderer, or serializer. Preserve graceful unknown-code fallback and the
  read-only offline safety boundary.

## Useful References

- [CADe_SIMU format and record grammar](CADESIMU_FORMAT.md)
- [CADe_SIMU programming guide and supported subset](CADESIMU_PROGRAMMING_GUIDE.md)
- [Roadmap and held simulator status](TODO.md)
- [Shared ISA-101 / IEC design contract](design_guidelines.md)
