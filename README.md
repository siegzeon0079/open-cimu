# open-cimu (`open-cimu`)

Pure-Python offline inspector & ISA-101.01 visualizer for CADe_SIMU schematics and PLC projects (`.cad` and extensionless files).

English | [Español](README.es.md)

[![Version](https://img.shields.io/badge/version-v0.9.17-2563EB)](https://github.com/siegzeon0079/open-cimu/releases/tag/v0.9.17)
[![CI](https://github.com/siegzeon0079/open-cimu/actions/workflows/ci.yml/badge.svg)](https://github.com/siegzeon0079/open-cimu/actions/workflows/ci.yml)
[![Pages](https://github.com/siegzeon0079/open-cimu/actions/workflows/pages.yml/badge.svg)](https://siegzeon0079.github.io/open-cimu/)
[![Python](https://img.shields.io/badge/python-%3E%3D3.11-3776AB)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/dependencies-zero%20(stdlib)-16A34A)](#overview--key-features)
[![License: MIT](https://img.shields.io/badge/license-MIT-0F172A)](LICENSE)

Live demo (synthetic English-only dossiers): <https://siegzeon0079.github.io/open-cimu/>

---

> [!NOTE]
> **Early Development (0.x):** open-cimu is under active development; behavior and interfaces may change.
>
> **AS-IS / NO WARRANTY:** This software is provided AS IS, without warranties of any kind. See [LICENSE](LICENSE).

## Overview & Key Features

- **Zero-Dependency Pure-Stdlib Core (`>=3.11`):** No third-party runtime packages. Everything runs locally via the CLI — files never leave your machine.
- **CADe_SIMU Stream Detection:** Magic-sniffs the `CADe_SIMU*` header in both `.cad` and extensionless files, plus `.zip` wrapper archives (recursive up to `MAX_ZIP_DEPTH = 3` with a shared cumulative decompressed-byte budget). Multiple streams inside one `.zip` form a single multi-sheet project with deterministic member ordering.
- **Clean-Room Record Parser:** Exact variable-length record tokenizer for the single-line cp1252 stream — standard 25-token records, 26-token pneumatic cylinder records (`10500`/`10501`), trailer sheet size (`279x210`, `400x400`, ...), and title-block metadata (date, title).
- **135 Verified Type Codes:** The supported catalog spans power, protection, contacts/coils, motors, PLC I/O and sensors, pneumatics, automation, and drawing graphics. Unknown types retain geometry, labels, and net metadata.
- **Additional mapped codes completing the 135-entry catalog:** `5001`/`5002`/`5008` fuse holders, `6011`/`6017` breakers, `7018` pictorial contactor, `8100` pictorial control block, and `9041` phase-failure relay. See the [complete family inventory and pin-mapping guide](docs/CADESIMU_PROGRAMMING_GUIDE.md).
- **Union-Find Electrical Netlist:** Netlist extraction over wire endpoints, junction dots (junction-on-segment guarantee for orthogonal T-joints), coincident pin-to-pin abutments, and exact component pin geometry (including wire endpoints landing on wire interiors without an explicit junction dot, and verified multi-pin maps for contactors, breakers, motors, field devices, coils, lamps, sensors, and supply bars), with the file-declared `net1`/`net2` ids as a secondary cross-check (un-simulated gate-to-coil wires can carry `net_id = 0` and are recovered geometrically). All edges and cross-references are keyed by a sequential record index — `rec_id` is not unique in real files.
- **Ladder/FBD Rung Boolean & ST Solver:** Every coil (`=`/`S`/`R`) is solved by strict Right-to-Left backtracking through contacts, FBD gates, and TON timers to the `+24V` rail, with memoization, a cycle guard, and a block handler registry for future blocks (`TOF`, `CTU`, `CTD`, `NOT`, `XOR`). Output is deterministic IEC 61131-3 ST / Boolean text, ordered by coil position.
- **PLC I/O & Pneumatic Cross-Reference:** LOGO! and S7-1200 terminals are traced to wired field devices and cross-referenced against contact usage and coil drivers; limit switches and solenoids link to their pneumatic cylinders by tag subfields (extend / retract / retracted / extended sensor roles).
- **Pneumatic Sequence of Motion (C1.4):** Decodes cylinder valve modes (`0` = monostable 3/2, `1` = monostable 5/2, `6` = bistable 5/2) so stale tail fields never link as retract solenoids, and simulates solved PLC equations via a safe recursive-descent Boolean evaluator (zero `eval()`) to emit clean `A+`/`A-` motion tables (leading `-` normalized on IEC tags like `-A`), cycle detection, and formula-neutralized `sequence.csv` export.
- **Rule-Based Lint Engine (12 rules):** Seven logic rules — unused wired inputs, undriven wired outputs, unwired logic references, duplicate normal coils, tag case mismatches, and solenoids shared across cylinders — plus five structural rules — floating pins (non-electrical graphics/annotations/GRAFCET markers and the 8023 2D panel element are excluded), shorted coils (same-net or unconditional TRUE rungs), rails without loads, duplicate unique-tag labels, and PLC address collisions — each a small independent function registered in one tuple.
- **Theme-Aware SVG Schematics:** Full-sheet schematics on real sheet dimensions with color-coded power rails and wires, crisp IEC 60617 glyphs for every mapped code (diagonal switch-blade contacts, breaker trip crosses, proximity sensor heads in dedicated presentation-only `svg_iec.py` / `svg_iec_extra.py` symbol modules, ISO 1219-1 cylinders with piston and rod, IEC 61131-3 ladder timers/counters, motors/generators, IEC 60848 GRAFCET steps and transitions, and extra PLC blocks in the presentation-only `svg_automation.py` module), and clean labeled bounding-box fallbacks for unmapped codes — Dark/Light ISA-101 CSS tokens throughout. The 44px title banner lives in its own `<g class="svg-hdr">` group: cropped from the inline dossier view (the card header already shows title, `Sheet N/M`, and size pills) and restored for standalone SVG/PNG exports, while raw `width`/`height` stay exact sheet geometry — and content overflowing the declared sheet bounds auto-expands the `viewBox` (14-unit right / 6-unit bottom pads, only on the overflowing axis) so nothing is ever cropped.
- **Label Cross-Reference Table (C2.2):** Pure `label -> nets -> connected components` index (`label_xref.py`) grouping multi-instance relays/contacts case-insensitively with deterministic sorting, filterable pure-DOM card in `PLC I/O`, `xref labels` summary count, and formula-neutralized `xref.csv` export.
- **BOM Grouping by Type Code (C2.3):** Pure `bom.py` aggregator grouping components by `type_code` with family, description, quantity, unlabeled count, and sorted unique tags (sorted by `(-count, type_code)`), rendered as a `BOM Summary by Type Code` card at the top of the BOM tab and exported via formula-neutralized `bom_grouped.csv`.
- **IEC 61131-3 LAD/FBD SVG Lowering (C3.1):** Pure `logic_svg.py` lowers solved rung equations into XML-valid, theme-aware LAD and FBD SVGs (baked `44px` header strip, flush contact bars, curved `<path>` coil arcs, ISA-101 `TON`/gate boxes, `<circle>` inversion bubbles, no redundant 1-input gates), toggleable directly inside the `PLC I/O` equations card.
- **PLCopen TC6 0201 XML Export (C3.2):** Pure `plcopen_xml.py` exports solved ladder/FBD rungs as well-formed PLCopen TC6 0201 XML with `BOOL`/`TON` `localVars` (`%IX`/`%QX` addresses for mapped PLC I/O), ST body round-trip comments, unsolved-rung documentation notes, CLI `--plcopen-out`, and a `Download plcopen.xml` button in the Export tab.
- **Interactive ISA-101.01 HTML Dossier:** 6-tab layout (`Schematics`, `Components (BOM)`, `Netlist / Wires`, `PLC I/O` + Boolean/ST equations, Pneumatic Sequence of Motion, and Label Cross-Reference panels, `Lint`, `Export` incl. `bom_grouped.csv`, `xref.csv`, and `sequence.csv`), edge-to-edge schematic cards with a `Fit | 100%` (`Ajustar | 100%`) zoom toggle and `Copy PNG` / `Save PNG` / `Download SVG` export buttons (2× HiDPI, header banner restored on export), a localized per-sheet selector for multi-sheet ZIP projects (switching every tab and the header KPIs), cross-sheet net prefixing (`S1:+24V`, ...), Light/Dark theme toggle, `EN | ES` language toggle with localized lint messages, `Classic | Compact` layout toggle with a rail navigation and Overview KPI grid, restrictive CSP meta header, and CSV formula neutralization in every export (multi-sheet CSVs add a `sheet` column; ST listings get per-sheet headers).
- **Security & Safety:** Bounded resource limits (`limits.py`) against zip bombs and runaway record counts, JSON payload script-breakout defense, CSV formula neutralization (`csv_safe_cell()`), and 100% local read-only inspection.

---

## Supported Format Matrix

| Format | Extension | Description | `v0.9.17` Status |
| :--- | :--- | :--- | :--- |
| **CADe_SIMU schematic** | `.cad` | Single-line cp1252 `CADe_SIMU*` stream | Full components, wires, nets, SVG, dossier |
| **CADe_SIMU schematic** | *(none)* | Extensionless stream (magic-sniffed) | Full components, wires, nets, SVG, dossier |
| **Bundle archive** | `.zip` | Wrapper archive containing CADe_SIMU files | Recursive (`MAX_ZIP_DEPTH = 3`) |

---

## Quick Start

### Local CLI
```bash
open-cimu --version                    # open-cimu 0.9.17
open-cimu inspect path/to/project.cad  # human summary (or extensionless file / .zip)
open-cimu inspect path/to/project --json
open-cimu report path/to/project.cad -o dossier.html --json-out project.json --csv-out bom.csv
```

Install from source (dev extras for tests/lint):
```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
```

Or run without installing anything:
```bash
PYTHONPATH=src python3 -m open_cimu inspect path/to/project.cad
```

---

## Sibling Ecosystem

| Repository | Target Platform | Formats |
| :--- | :--- | :--- |
| **[open-smc2](https://github.com/siegzeon0079/open-smc2)** | Omron Sysmac Studio | `.smc2` |
| **[open-awl](https://github.com/siegzeon0079/open-awl)** | Siemens STEP 7 (Classic) | `.s7p`, `.zip` |
| **[open-zap](https://github.com/siegzeon0079/open-zap)** | Siemens TIA Portal | `.zap*`, `.ap*` |
| **[open-ab](https://github.com/siegzeon0079/open-ab)** | Rockwell / Allen-Bradley (Studio 5000, RSLogix 500, CCW, PanelView, PowerFlex) | `.ACD`, `.L5X`, `.L5K`, `.RSS`, `.ccwarc`, `.apa`, `.csf`, `.iuux` |
| **[open-loguito](https://github.com/siegzeon0079/open-loguito)** | Siemens LOGO!Soft Comfort | `.lsc`, `.lld`, `.lma`, `.lnp`, `.mnp`, `.zip` |
| **[open-cimu](https://github.com/siegzeon0079/open-cimu)** | **CADe_SIMU** | **`.cad`, extensionless, `.zip`** |

---

## Development & Verification

```bash
.venv/bin/ruff check .
.venv/bin/pytest -q
.venv/bin/python3 -m open_cimu --version
git diff --check
```

- Parallel local sample corpus testing: `python scripts/test_samples.py -j 4` (`Samples/` is local-only and gitignored — real corpus files are never committed).
- [docs/CADESIMU_FORMAT.md](docs/CADESIMU_FORMAT.md) — clean-room stream layout, record tokenizer, and type-code catalog.
- [docs/CADESIMU_PROGRAMMING_GUIDE.md](docs/CADESIMU_PROGRAMMING_GUIDE.md) — supported static programming subset, type families, and topology rules.
- [docs/architecture.md](docs/architecture.md) — module boundaries and end-to-end CLI / dossier / Pages data flow.
- [docs/TODO.md](docs/TODO.md) — roadmap.
- [docs/design_guidelines.md](docs/design_guidelines.md) — locked byte-for-byte ISA-101 / IEC sibling design contract (never edited here).

---

## Disclaimers & Notices

### Trademark & Non-Affiliation
`open-cimu` is an independent, clean-room open-source project. CADe_SIMU is a third-party schematic simulation tool; this project is not affiliated with, endorsed by, or sponsored by its author. All product names are used for identification purposes only.

### Engineering & Industrial Safety
This tool is provided for **read-only offline inspection, documentation, and educational review only**. It must **not** be used as the sole basis for safety-critical decisions, commissioning, or modifying live industrial control systems. Always verify logic in the official vendor engineering environment before deploying to physical hardware.

### Clean-Room & Privacy
`open-cimu` is implemented in pure Python using clean-room analysis of public/cleartext file structures. It never modifies or re-saves vendor files, enforces bounded resource limits against hostile archives, and runs 100% locally with zero telemetry or file uploads.

### AI-Assisted Development
Portions of this codebase, documentation, and test suite were developed with AI coding assistance and reviewed, tested, and verified by the maintainer.
