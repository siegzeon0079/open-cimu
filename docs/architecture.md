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

### Geometry and Netlist

[`netlist.py`](../src/open_cimu/netlist.py) builds an electrical graph with
union-find over wire endpoints, endpoint-on-segment connections, explicit
junctions, verified component pins, and coincident pin-to-pin contacts.
Declared `net1`/`net2` IDs are secondary cross-checks, not the geometry
authority. Component pin maps are keyed by type code and offsets relative to
the component anchor.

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

[`model.py`](../src/open_cimu/model.py) defines the plain data objects passed
between layers:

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

The browser assets live in
[`src/open_cimu/assets/`](../src/open_cimu/assets/), not a root `web/`
directory. `dossier.js` builds tables with DOM APIs; HTML is generated with
escaping, JSON payloads escape `<`, and the dossier carries a CSP meta policy.
The browser is presentation and export UI; the Python analysis remains the
source of the computed dossier.

## GitHub Pages and Pyodide Wheel

[`scripts/build_pages.py`](../scripts/build_pages.py) creates synthetic demo
dossiers and the Pages shell. It also builds a pure-Python wheel containing the
package modules and CSS/JS assets; the browser-side Pyodide flow uses that wheel
for local analysis. The Pages workflow builds `site/`, uploads it as an
artifact, then deploys only after the build job succeeds.

## Extension Points

- Add a verified code description to `parser_cad.TYPE_CATALOG`; add exact
  electrical pins in `netlist.PIN_OFFSETS` or `PLC_PIN_MAPS` only when verified.
- Add solver support by registering a pin-aware driver in
  `logic_solver.DRIVER_HANDLERS`; do not change graph traversal for each block.
- Add lint rules as independent functions in `lint.LINT_RULES`.
- Keep new work in the layer that owns it: parser, netlist, analysis, model,
  renderer, or serializer. Preserve graceful unknown-code fallback and the
  read-only offline safety boundary.

## Useful References

- [CADe_SIMU format and record grammar](CADESIMU_FORMAT.md)
- [CADe_SIMU programming guide and supported subset](CADESIMU_PROGRAMMING_GUIDE.md)
- [Roadmap and held simulator status](TODO.md)
- [Shared ISA-101 / IEC design contract](design_guidelines.md)
