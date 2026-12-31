# Changelog

All notable changes to `open-cimu` are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.9.17] - 2026-12-30

### Added
- Pages build loader now guards against stale concurrent loads and cleans MEMFS state.
- Added the CADe_SIMU agent guide and architecture overview; CI now includes Python 3.13.
- Added Early Development (0.x) and AS-IS/no-warranty notices to both READMEs.

### Changed
- Version bumped to `0.9.17`.

## [0.9.16] - 2026-12-29

### Added
- **Final 8 Corpus-Verified Real-Schematic Codes (127 -> 135):** Added `5001`/`5002` (2-pole fuse / disconnect and fuse holder, pins `1/3/2/4`), `5008` (3-pole fuse holder, pins `1/3/5/2/4/6`), `6011` (2-pole thermal-magnetic breaker, span `21`), `6017` (3P+N molded-case breaker 2D panel unit, pins `N/1/3/5/2/4/6`), `7018` (3-pole contactor 2D pictorial panel unit, pins `A1/A2/1..6`), `8100` (2D pictorial pushbutton / control block, pins `.1/.3/.2/.4`), and `9041` (phase-failure relay / voltage monitor `RFF`, pins `L1/L2/L3`) with exact wire-endpoint verified offsets in `netlist.py` and crisp pure-presentation IEC / 2D-panel SVG glyphs. Corpus unmapped-code warnings drop `33 -> 24` — all remaining occurrences live only in the two `Simbologia` legend sheets — and `floating_pin` falls `327 -> 323` (`-4`) while genuinely unwired pins stay flagged.

### Changed
- Version bumped to `0.9.16`.

## [0.9.15] - 2026-12-29

### Fixed
- **Rotated Horizontal Auxiliary/Timer Contact Pin Offsets:** Rotated horizontal `7000`/`7001`/`7004`/`7005`/`7008`/`7009` contacts (bbox centered on the wire axis, glyph right of the anchor) now expose their second terminal on the right edge at `(bx + w, 0)` instead of `(0, 12)`, so their horizontal wires join cleanly. Eliminates 3 false `floating_pin` warnings across the local corpus without loosening truly floating contacts (corpus `floating_pin` 330 → 327).

### Changed
- Version bumped to `0.9.15`.

## [0.9.14] - 2026-12-29

### Added
- **5 Verified Terminal / Connector Marker Codes (122 -> 127):** The type-code catalog grows with corpus-verified `4002` (connector bridge/link line marker preserving real `x2`/`y2` endpoints), `4003`/`4004` connector markers, `4011` 2-pin terminal block/connector (exact pins `(0, 0)` and `(0, 12)`), and `4012` wire-end terminal label marker. `4012` renders as a compact circle + terminal label (`Y1`, `13`, `A1`, ...) with no `#4012` dashed fallback box; `4002`/`4003`/`4004`/`4011` render cleanly per verified corpus geometry. Passive terminal markers are excluded from `floating_pin`. Corpus unmapped-code warnings drop 66 -> 33 (16 in `Relé de interface Weg.cad`, 17 in `Arranque_1.cad`) with no new parse or lint warnings.

### Fixed
- **Defensive Left-Edge `viewBox` Padding:** Negative-x schematic content that would fall left of the `0`-origin viewBox now expands `viewBox` `min_x` with a 6-unit left pad, while fitting sheets keep their exact declared SVG output byte-for-byte. Verified the 16 pneumatic `(A+B+)` files: their negative `x2=-336` / `y2=-21` cylinder drag residue is already ignored by the parser, so emitted geometry stays within bounds.

### Changed
- Version bumped to `0.9.14`.

## [0.9.13] - 2026-12-29

### Fixed
- **Systemic Netlist Pin-Attachment Root Cause:** Wire endpoints landing on the interior of another wire now union as T-joints even when CADe_SIMU omits an explicit `4001` junction dot; interior-interior crossings still stay separate. Added verified multi-pin geometry for multi-pole contactors/breakers/fuses/overloads, 3-phase motors, field contacts/devices, coils/lamps, sensors, supply bars, terminal strips, and changeover contacts, with orientation-aware handling for rotated and vertical symbols. Corpus `floating_pin` warnings fall 1048 -> 336 (300 remaining are genuinely unwired pins, including unconnected terminals in symbol-only sheets) and PLC input mapping improves 162/186 -> 179/186 without loosening floating detection.
- **Non-Electrical Components No Longer Flagged as Floating Pins:** `graphic`, `annotation`, `marker`, and `grafcet` families plus codes `20000`, `1`, `2`, `6`, `8`, and `8023` (2D panel element) are excluded from `floating_pin`.
- **PLC I/O KPI Pill / Tab Count Parity:** The top `PLC I/O` KPI pill now uses the total `plc_io` row count, matching the `PLC I/O (N)` tab badge across all schematics instead of showing only mapped rows.
- Version bumped to `0.9.13`.



### Added
- **25 Verified Automation Codes (97 -> 122):** The type-code catalog grows with codes verified against the local corpus: ladder timers and counter (`10067`/`10068`/`10069` IN/Q timer blocks with time base + preset subfields, `10063` R/C/D/Q counter with preset/accum), motors (`1003` 2-winding, `1004` wound-rotor K/L/M, `1006` DC/PM A1/A2, `1007` DC shunt with field F1/F2), power equipment (`1051` 3-phase resistor bank, `1052` 3-phase autotransformer, `1053`-`1055` generators, `1057`/`1058` DC generators/variators, `1061` drive controller with parameter tail), IEC 60848 GRAFCET elements (`10100` initial step, `10101` step, `10102` transition, `10103` action block, `10106` link node, `10108` tag marker), and extra PLC blocks (`10204` input strip I0.x, `10205` output strip Q0.x, `10206` generic -CLP module whose tail carries the IP address). Corpus unmapped-code warnings drop 174 -> 67 with zero new lint findings (six files lose one `floating_pin` warning each).
- **Pure-Presentation `svg_automation.py`:** New presentation-only glyph module (imports nothing but `xml.sax.saxutils`, AST purity-tested) rendering IEC 61131-3 ladder timer/counter blocks (IN/Q pin tags, PT/TB presets, PV/CV counters), IEC 60617 rotating machines (M/G circle + current marker + terminal tag rows), power equipment, IEC 60848 GRAFCET double-square initial steps, steps, transition bars with condition text, action rectangles, and the generic PLC strips/module — dispatched cleanly from `render_svg.py` after the IEC 60617 glyphs.
- **Ladder Timer `10068` Pin Contract:** exact verified pins `IN=(x, y)` / `Q=(x+15, y+6)` (same contract as the `10066` TON), wire-endpoint verified on the tank-control corpus record 279 (`x=381, y=105, bx=-3, by=-9, bw=21, bh=15`) and the Ativ rungs.
- Version bumped to `0.9.12`.

### Fixed
- **`20000` `XXX` Placeholder Markers:** `XXX` (or empty) `20000` simulation markers no longer render their `<text>` AND are excluded from the sheet overflow bounds, so stray bottom-left `XXX` markers (e.g. at `(42, 486)`) no longer inflate the viewBox height; real marker labels still render.
- **PLC Terminal Labels & Header/IP Placement:** wired `10202`/`10203` terminal labels (`I0.0..I0.5`, `Q0.0..Q0.7`, `L1/N/PE/L+/M/1M`) now render rotated -90 degrees vertically inside the top/bottom inner edges so 6-unit-spaced terminals never collide horizontally, and the module label + IP address (`192.128.000.001`) moved into the mid-body, well clear of both terminal label zones and the wires.
- **Supply Rail Labels Above the Bar:** phase/rail labels on `3004`/`3005`/`3007`/`3011` supply bars (L1/L2/L3/PE, L1/L2/L3/N/PE) shifted cleanly above the rail bar so they never overlap the bus bar or the vertical phase wire stubs dropping below it.

## [0.9.11] - 2026-12-29

### Added
- **44 Verified High-Frequency Codes (53 -> 97):** The type-code catalog grows with codes verified against the 98-file corpus: drawing primitives and simulation markers (`2`-`6`, `20000` — no dashed fallback box, never flagged as unmapped electrical codes), power rails and supplies (`3002` PE earth terminal, `3004` L1/L2/L3, `3007` 3-phase+N+PE, `3011` supply bar, `3012` 1-phase transformer, `3013`/`3014` DC power supplies), circuit breakers (`6000`-`6003`, `6006` RCD, `6008`-`6010` thermal-magnetic), contactor main contacts (`2000` 2-pole, `2008` 3-pole alt), the on-delay timer SPDT contact (`7007`), pushbuttons and contacts (`8005` mushroom e-stop, `8009`/`8013` roller limit NC, `8011` selector changeover, `8014` limit NO+NC, `8016`/`8018` thermal overload NO and NO+NC, `8023` panel pushbutton), the `75xx` proximity/magnetic sensor family, and pilot lamps (`9009` indicator, `9013` flashing) — every new electrical code rendered as a crisp IEC 60617 vector symbol in a new presentation-only `svg_iec_extra.py` (power/protection + control/sensors, pure `xml.sax.saxutils`).
- Version bumped to `0.9.11`.

### Fixed
- **ISO 1219-1 Pneumatic Cylinders (`10500`/`10501`):** the barrel now carries the internal piston head bar and a horizontal rod shaft exiting through the right end-cap (instead of a hollow box with a floating bracket), and the rod tip joins the sheet overflow calculation so cylinders near the right sheet edge are never clipped by the frame.
- **`-X` Placeholder Suppressed on All Rails:** the default `-X` placeholder label is now suppressed on every rail code (`3000`-`3005`, `3007`, `3008`-`3011`), so DC `+24V`/`0V` and 3-phase rails never stamp `-X` over adjacent components; custom labels still render.
- **PLC Block Terminal Labels:** wired PLC terminals (`10202` LOGO!, `10203` S7-1200) render their names (`I1`..`I8`, `Q1`..`Q4`, ...) along the top/bottom inner edges of the block via `.pin-lbl`, keyed by the sequential record index (rec_id is not unique in real files).

## [0.9.10] - 2026-12-29

### Changed
- **Modular SVG Renderer Split:** The pure IEC 60617 electromechanical symbol renderers (motors, contactor poles, fuses, thermal overloads, auxiliary/timer/pushbutton contacts, coils, L/N rails, supply bar, solenoids, pilot relays, and graphics/annotations) moved from `render_svg.py` into a new presentation-only `svg_iec.py` module with a clean `render_iec_component(ctx, comp)` entry point. `svg_iec.py` imports zero package modules (no solver, diagnostics, or cross-reference engines), and `render_svg.py` now focuses on the sheet context, viewBox/overflow framing, wires/nets, PLC/pneumatic/ladder/gate glyphs, and `<style>` assembly.
- **IEC 60617 Switch Blades:** Contactor, auxiliary, timer, pushbutton, and limit-switch contacts (`2001`, `2006`, `7000`–`7009`, `8000`/`8001`/`8004`/`8008`, `8012`, `8017`) replace the old chevron break with a true diagonal IEC blade — hinged at one pin, reaching up-left toward the stationary contact, open gap on NO and resting on a short stationary bar on NC — while keeping the dashed 3-pole mechanical link, the timer umbrella arcs, and the pushbutton/overload actuators.
- Version bumped to `0.9.10`.

### Fixed
- **Motor `1001` Terminal Mapping & Centering:** the star-delta motor bottom row now renders `W2`/`U2`/`V2` (the old off-by-one drew `PE`/`W2`/`U2`), the `M / 3~` circle is centered under `U1/V1/W1` (aligned with `V1`), phase leads tie `U1/V1/W1` to the top arc and `W2/U2/V2` to the bottom arc, and `PE` ties cleanly to the right side of the housing.
- **Thermal Overload `6007` Conductor Detour:** each pole's conductor now steps around the 3-sided IEC bimetallic heater bump (`top lead -> left -> down -> right -> bottom lead`) instead of cutting a zigzag through the heater rectangle.
- **L/N Rail `-X` Collision:** the default `-X` placeholder label is suppressed on `3000`/`3001` rails so it never overlaps adjacent fuse labels (`F21`/`F22`); custom non-placeholder labels still render.
- **Right-Edge Label Breathing Room:** sheets whose content overflows `sheet.width` now gain a 14-unit right pad (was 6) so right-edge labels are never flush against the expanded frame; the bottom overflow pad stays 6 units, and fitting sheets keep their exact declared geometry byte-for-byte.

## [0.9.9] - 2026-12-29

### Fixed
- **CSP-Safe Save/Copy PNG:** `svgToCanvas` now feeds the serialized SVG to the rasterizer as a `data:image/svg+xml;charset=utf-8,` URL (via `encodeURIComponent`) instead of a `blob:` URL, which the dossier CSP `img-src data:` silently blocked — Save PNG and Copy PNG work again without relaxing the CSP meta header. A failed save now flashes `Save failed` / `Fallo al guardar` on the clicked button instead of failing silently.
- **Auto-Expanded SVG `viewBox`:** Schematic content overflowing the declared sheet bounds (components or wires placed beyond `sheet.width`/`sheet.height`) now grows the emitted `width`/`height`/`viewBox` and the `.sheet-frame` — with a 6-unit right/bottom pad only on the overflowing axis — so oversized schematics are never cropped in `Fit` or `100%` mode. Sheets whose content fits keep their exact declared geometry byte-for-byte.

### Added
- **23 Verified Electromechanical / PE / Annotation Codes:** The type-code catalog grows from 30 to 53 verified codes: 3-phase motors (`1000` U1/V1/W1/PE, `1001` star-delta 6-terminal), contactor main contacts (`2001` 3-pole, `2006` 1-pole), the 3-phase supply rail (`3005` L1/L2/L3/PE), PE wire (`4010`, dashed `.wire-pe`), fuses (`5000`, `5003`), thermal overload relay (`6007`), auxiliary and timer contacts (`7000`/`7001`/`7004`/`7005`/`7006`/`7008`/`7009`), pushbutton NC (`8001`), thermal overload NC (`8017`, 95/96), and coils (`9000` contactor, `9004` TON X-box, `9005` TOF filled-box) — each rendered as a crisp IEC 60617 vector symbol, plus non-electrical graphics/annotations (`1`/`8`) that never draw a fallback box and never raise unmapped-code lint warnings.

### Changed
- Version bumped to `0.9.9`.

## [0.9.8] - 2026-12-29

### Fixed
- **Edge-to-Edge Schematic Canvas Parity:** Schematic cards now render the SVG flush with the card edges (`.sheet-body` padding removed, `--svg-bg` background, `width:100%` Fit mode) eliminating the dead right-side space on wide sheets; the redundant inner `.sheet-frame` stroke is suppressed inline so only the card's single outer border shows (standalone exported SVGs keep their frame stroke).
- **Duplicate Header Banner Crop:** The 44px in-SVG title strip (now wrapped in a dedicated `<g class="svg-hdr">`) is hidden and cropped from the inline dossier view — the `.sheet-head` strip already carries the title, `Sheet N/M`, and size pills — with the original geometry preserved on `data-orig-viewbox`/`data-orig-height` so PNG/SVG exports restore the full banner. Raw SVG `width`/`height` attributes are unchanged.

### Added
- **Schematic Toolbar Parity:** Each schematic card header gains a `Fit | 100%` (`Ajustar | 100%`) zoom toggle (natural-scale mode with horizontal scroll), `Copy PNG` (2× HiDPI `canvas.toBlob` → clipboard with EN/ES `Copied`/`Copy failed` feedback), and `Download SVG` (restored standalone SVG via the shared `cloneRestoredSvg` helper), alongside the existing `Save PNG`; `saveSvgAsPng` was refactored onto the same restore path. Zero `innerHTML`, pure DOM construction.

### Changed
- Version bumped to `0.9.8`.

## [0.9.7] - 2026-12-29

### Fixed
- **Pyodide Blob-URL iframe load:** Local-file dossiers now load the iframe from the raw Blob URL (no `?embed=1` query appended), fixing the blank iframe when Pyodide renders a dropped file client-side.

### Added
- **Classic | Compact Layout Toggle:** New `Classic | Compact` segmented control in the Pages shell (persisted in `cimu-layout`, synced to the iframe via `open-cimu-layout`), a Compact rail with anchor navigation and Overview KPI grid, and a Classic header/KPI refresh (global `box-sizing: border-box`, natural `67px` header, count-first pills trimmed to core metrics).

## [0.9.6] - 2026-12-29

### Fixed
- **Escaped Pyodide Bootstrap + JS Syntax Guard:** Serialized the Pyodide Python bootstrap snippet with `json.dumps(...)` so the generated outer-shell `<script>` has no literal newlines inside string literals, and added a `node --check` regression test for every inline script in the generated `index.html` plus a pure-Python newline guard.

## [0.9.5] - 2026-12-29

### Fixed
- **Unified Theme/Lang Storage & Active Demo Selection:** Outer Pages shell now shares `cimu-theme` and `cimu-lang` localStorage keys with `dossier.js`, syncs theme/lang to the iframe immediately after wiring and on every `load` event (including cache hits), and pre-selects the first loaded demo in `#demo-select` instead of the disabled placeholder.

## [0.9.4] - 2026-12-29

### Added
- **Cache-Busting + Lazy Pyodide Local-File Drop Zone:** Versioned `?embed=1&v=<version>` cache-busting on the first iframe load and every demo switch; a pure-stdlib `build_wheel()` step packaging `open_cimu` (`.py` modules + dossier CSS/JS assets + valid `dist-info` `METADATA`/`WHEEL`/`RECORD`) into `site/wheels/open_cimu-<version>-py3-none-any.whl` with zero external build tools; and an interactive Row 2 drop zone (`.cad`, extensionless `CADe_SIMU*`, `.zip` — no restrictive `accept=` that would hide extensionless files in file pickers) that lazily loads Pyodide from the CDN only when a file is dropped or selected, unpacks the local wheel into the in-browser filesystem, runs `find_cad_streams` → `analyze_streams` → `render_dossier_html` fully client-side, and renders the dossier via a Blob-URL iframe (`URL.createObjectURL`, previous Blob revoked on reload, zero `srcdoc`) with inline EN/ES status messages.

### Changed
- Version bumped to `0.9.4`.

## [0.9.3] - 2026-12-29

### Fixed
- **Full `open-loguito` Visual Parity:** Defined `--logic-hdr-bg` and `--logic-hdr-line` in both themes so LAD/FBD SVG header strips are legible in Dark mode; added `box-sizing: border-box` on `.logic-svg` to eliminate the `100% + 2px` horizontal scrollbar; added `.hdr-title` + `.dossier-sub` subtitle; always tinted ISA-101 severity pills; appended live counts to tab labels; added pure client-side `2×` HiDPI `saveSvgAsPng` buttons on schematic and rung headers; replaced the shell standalone link with a reset-on-change `#2563EB` `Export…` dropdown wired via `open-cimu-export` `postMessage`.

## [0.9.2] - 2026-12-29

### Fixed
- **ISA-101 Visual Parity:** Raised `h1` to `20px`, `.card-title`/`.sheet-name` to `16px`, and `footer` to `12px`; moved `#kpis` into `<header>` (`padding: 8px 18px; min-height: 67px;`) so KPIs stay pinned across all tabs; removed double `.tab-panel` padding; added muted idle `.tab-btn` contrast; enabled wide-monitor fill on `.lad-svg` (`width: 100%`) and `.wide-svg` (`min-width: 100%`); added `BOM Groups`, `Xref`, and conditional `Seq Steps` KPI pills.

## [0.9.1] - 2026-12-29

### Fixed
- **GitHub Pages Shell & Theme Sync:** Aligned outer shell CSS tokens, `49px` Row 1 header, Row 2 dashed note + `#2563EB` standalone link, `postMessage` theme/lang sync (`?embed=1`), `html.embedded` chrome hiding, and single deduplicated ISA-101 severity KPI pills.

## [0.9.0] - 2026-12-29

### Added
- **C3.2 — PLCopen TC6 0201 XML Export (`plcopen_xml.py`):** Pure stdlib serializer (imports only `model`, `xml.etree.ElementTree`, and `datetime`) exporting single- and multi-sheet projects as well-formed PLCopen TC6 0201 XML with `fileHeader`, `contentHeader`/`coordinateInfo`, per-sheet `<pou>` definitions, `BOOL` and `TON` `localVars` (with normalized `%IX`/`%QX` addresses for mapped PLC I/O), ST body round-trip fidelity, unsolved-rung documentation notes, and `Config0`/`Res0`/`MainTask` instances.
- **Export, CLI & HTML Dossier:** Re-exported `export_plcopen_xml` from `export.py`, added `--plcopen-out <path>` on `open-cimu report`, and added a `Download plcopen.xml` / `Descargar plcopen.xml` button in the Export tab backed by a script-safe JSON-embedded XML payload (zero `innerHTML`).

### Changed
- Version bumped to `0.9.0`; `README.md`, `README.es.md`, and `docs/TODO.md` synced for C3.2.

## [0.8.0] - 2026-12-29

### Added
- **C3.1 — IEC 61131-3 LAD/FBD SVG Lowering (`logic_svg.py`):** Pure presentation module (imports only `model` and stdlib) with a safe recursive-descent Boolean/ST parser (zero `eval()`) and `render_rung_lad_svg()`, `render_rung_fbd_svg()`, and `render_logic_svgs()`. Emits XML-valid, theme-aware SVGs with baked-in `44px` header strip, `LAD`/`FBD` pill, `MIN_LAD_WIDTH = 760`, `wide-svg` class above `1600px`, flush zero-gap contact bars, curved Bezier `<path>` coil arcs, ISA-101 slate `TON` boxes, FBD `<circle>` inversion bubbles, no redundant 1-input gates, and single-body `=`/`S`/`R` assignment boxes.
- **HTML Dossier LAD/FBD Toggle:** Added compact `LAD | FBD` segmented toggle inside the `Boolean / ST Rung Equations` card in the `PLC I/O` tab, rendering pre-baked SVG views per sheet with pure DOM cloning (zero `innerHTML`).

### Changed
- Version bumped to `0.8.0`; `README.md`, `README.es.md`, and `docs/TODO.md` synced for C3.1.

## [0.7.0] - 2026-12-29

### Added
- **C2.3 — BOM Grouping by Type Code (`bom.py`):** Pure module (imports only `model`) implementing `build_bom_groups()` to aggregate components by `type_code` with `family`, `description`, `count`, sorted unique `tags`, and `unlabeled_count`, sorted deterministically by `(-count, type_code)`.
- **Model, Export & CLI:** Added `BomGroup` dataclass and `ProjectDossier.bom_groups` (`summary_counts()["bom_groups"]`), `export_bom_grouped_csv()` (formula-neutralized, optional `sheet` column for multi-sheet projects; existing `export_csv()` schema unchanged), and `bom groups: <N>` in `open-cimu inspect`.
- **HTML Dossier:** Added pure-DOM, EN/ES-localized `BOM Summary by Type Code` / `Resumen BOM por tipo` card at the top of the BOM tab (`Type | Family | Qty | Unlabeled | Tags`), `Download bom_grouped.csv` button in `Export`, and `"bom"` in the thin-renderer DAG guard test.

### Changed
- Version bumped to `0.7.0`; `README.md`, `README.es.md`, and `docs/TODO.md` synced for C2.3.

## [0.6.0] - 2026-12-29

### Added
- **C2.2 — Label Cross-Reference Table (`label_xref.py`):** Pure module (imports only `model`) implementing `build_label_xref()` to group components by normalized label (`label -> nets -> connected components`), including 0-indexed `net_id=0` abutment nets, skipping empty labels, and sorting deterministically by key.
- **Model, Export & CLI:** Added `LabelXref` dataclass and `ProjectDossier.xref` (`summary_counts()["xref_labels"]`), `export_xref_csv()` (formula-neutralized, optional `sheet` column for multi-sheet projects), `xref labels: <N>` in `open-cimu inspect`, and `--xref-csv` on `open-cimu report`.
- **HTML Dossier:** Added pure-DOM, EN/ES-localized `Label Cross-Reference` / `Referencia cruzada` card with live text filter in the `PLC I/O` tab, `Download xref.csv` button in `Export`, and `"label_xref"` in the thin-renderer DAG guard test.

### Changed
- Version bumped to `0.6.0`; `README.md`, `README.es.md`, and `docs/TODO.md` synced for C2.2.

## [0.5.0] - 2026-12-29

### Added
- **C2.1 — Structural Lint Rules (5 new rules, 12 total):** Five independent declarative rules appended to `LINT_RULES`, each a small read-only function over `LintContext`:
  - `floating_pin` (warning): component pins wired to nothing or to a net with no other component — PLC modules are skipped (spare I/O terminals are normal) and rails are deferred to `rail_without_load`. Net ids are 0-indexed (`0` is a valid net), so the check tests `None`/pin-count, never falsiness.
  - `shorted_coil` (error): coils and loads with both terminals on the same net (direct short) OR solved rungs whose Boolean expression is the constant `TRUE` (unconditional rail-to-coil connection), deduplicated per coil.
  - `rail_without_load` (info): power rails whose nets carry no load — nothing but other rails or PLC-module power-supply terminals (`P1`/`P2`/`L1`/`N`/`PE`/`L+`/`M`/`1M`/`1L`); PLC I/O relay/signal terminals still count as loads.
  - `duplicate_label` (warning): two or more uniquely-tagged components (field devices, timers, PLC modules, cylinders, motor) sharing one tag — contacts, coils, rails, and FBD gates are intentionally excluded.
  - `address_collision` (error): multiple field devices wired onto one PLC I/O terminal net, multiple PLC modules claiming the same wired terminal address, and coils illegally driving PLC input terminals — deduplicated per `(reason, key)`.
- **LintContext read-only helpers:** `net_by_id()` (0-based net index -> `CadNet`) and `pin_to_net()` (`(component idx, pin name)` -> net index), plus module-level family constants `RAIL_CODES`, `COIL_AND_LOAD_CODES`, `FIELD_DEVICE_CODES`, and `UNIQUE_TAG_CODES`.
- **Structural baseline on the 22-file local corpus:** 8 `floating_pin`, 0 `shorted_coil`, 6 `rail_without_load`, 1 `duplicate_label`, 0 `address_collision` — with the solver/lint/cross-reference gates unchanged (198/198 coils solved, 0 `logic_input_unwired_on_plc`).

### Changed
- Version bumped to `0.5.0`; README/README.es updated to the 12-rule lint engine.

## [0.4.1] - 2026-12-29

### Fixed
- **Pneumatic notation cleanup (`pneumatic_seq.py`):** Strip leading IEC prefix dashes (`-A`, `-B`) from cylinder display tags so motion sequences render cleanly (`A+ -> (A-B+)` instead of `-A+ -> (-A--B+)`).
- **Dynamic HTML dossier version (`render_html.py`):** Wire `payload["version"]` to `open_cimu.__version__` instead of the hardcoded `"0.3.0"`, and update `tests/test_html.py` to assert against `__version__`.
- **Thin-renderer DAG guard (`tests/test_html.py`):** Add `"pneumatic_seq"` to the banned imports tuple in `test_renderer_has_no_analysis_logic()`.

### Changed
- **Bilingual README sync (`README.md`, `README.es.md`):** Update version badge, status table header, and CLI `--version` example to `0.4.1`, and document C1.4 Pneumatic Sequence of Motion (valve-mode decoding, `A+`/`A-` table, and `sequence.csv` export).

## [0.4.0] - 2026-12-29

### Added
- **C1.4 — Pneumatic Sequence-of-Motion Extractor (`pneumatic_seq.py`):** Pure module consuming solved rung equations, PLC I/O mappings, and cylinder valve-mode metadata to extract deterministic `A+`/`A-` motion sequences (`PneumaticSequence`, `PneumaticStep`) via a safe recursive-descent Boolean evaluator (zero `eval()`) and bounded synchronous-scan simulation (`MAX_MICRO_SCANS = 16`, `MAX_MACRO_STEPS = 16`, cycle detection).
- **Cylinder Valve-Mode Decoding (`parser_cad.py`, `plc_xref.py`):** Decodes `tokens[19]` (`0`=monostable 3/2, `1`=monostable 5/2, `6`=bistable 5/2) into `params["valve_code"]` and `params["valve_type"]`, preventing stale `tail_extra` text on monostable cylinders from linking as active retract solenoids.
- **Dossier, Export & CLI Integration:** `export_sequence_csv()` (formula-neutralized), `Pneumatic Sequence of Motion` card in the `PLC I/O` tab + `Download sequence.csv` in `Export` (pure DOM, EN/ES localized), and `pneumatic sequence:` line in `open-cimu inspect`.

## [0.3.0] - 2026-12-29

### Added
- **C1.2 — Multi-Sheet ZIP Dossiers:** Several CADe_SIMU streams inside one `.zip` archive are parsed and analyzed as a single multi-sheet project with deterministic ordering by normalized archive member path (recursive `MAX_ZIP_DEPTH = 3` and the shared cumulative decompressed-byte budget are unchanged).
- **Cross-Sheet Net Prefixing:** Net names are deterministically prefixed `S<idx>:` (`S1:+24V`, `S2:+24V`, ...) for multi-sheet projects, applied before analysis so PLC I/O channel net references stay consistent; single-sheet outputs are 100% backward-compatible (no prefixes).
- **ISA-101 Sheet Selector (HTML dossier):** Localized EN/ES `<select>` in the header (hidden when there is only one sheet) that switches the active sheet across all tabs (`Schematics`, `Components`, `Netlist / Wires`, `PLC I/O`, `Lint`), shows/hides each sheet's pre-generated SVG with pure DOM construction (zero `innerHTML`), updates the header KPI pills for the active sheet, and adds a project-wide `Sheets` KPI pill.
- **Multi-Sheet Exports:** BOM and PLC I/O CSVs gain a `sheet` column for multi-sheet projects (single-sheet schemas unchanged, all cells formula-neutralized); `logic.st` gains clear `(* Sheet N: <name> *)` section headers; `report --json-out` emits the full bundle (`{"source", "sheets"}`) instead of dropping extra sheets; `inspect` prints per-sheet summaries (`--- sheet N/M: <name> ---`).

## [0.2.0] - 2026-12-29

### Added
- **C1.3 — Modular Rung Boolean/ST Solver (`logic_solver.py`):** Backtracks strictly Right-to-Left from every Ladder/FBD coil (`=`/`S`/`R`) to the `+24V` rail nets through directed contacts (`L -> R`), FBD gates (`IN1, IN2 -> OUT`), and TON timers (`IN -> Q`), with memoization and a cycle stack guard against parallel-branch backfeed loops. Deterministic IEC 61131-3 ST / Boolean output (`AND`, `OR`, `NOT`, `TON(<label>, IN=<expr>, PT=<preset>)`) ordered top-to-bottom, left-to-right by coil `(y, x)`; block dispatch via a clean handler registry (`DRIVER_HANDLERS`) so future blocks (`TOF`, `CTU`, `CTD`, `NOT`, `XOR`) register in one place.
- **PLC I/O & Pneumatic Cross-Reference (`plc_xref.py`):** LOGO! (`10202`) and S7-1200 (`10203`) input/output terminals traced through the netlist to field inputs, solenoids, lamps, and motors, cross-referenced against Ladder/FBD contact usage and `=`/`S`/`R` coil drivers; limit switches (`-a0`, `-a1`, ...) and solenoids (`ev1`, `ev2`, ...) linked to pneumatic cylinders (`10500`/`10501`) by tag subfields with case-insensitive matching (device-centric `PneumaticLink` rows).
- **Declarative Lint Engine (`lint.py`):** Seven independent rule functions registered in `LINT_RULES` — `wired_input_unused_in_logic`, `wired_output_undriven_in_logic`, `logic_input_unwired_on_plc`, `logic_output_unwired_on_plc`, `duplicate_normal_coil`, `case_mismatch_tags` (all warnings) and `solenoid_shared_across_cylinders` (info) — each returning `LintFinding` records keyed by record idx.
- **Netlist Module Split (`netlist.py`):** Union-find extraction moved into its own focused module with the junction-on-segment guarantee (every `4001` junction on a wire interior unions with it) and duplicate-`rec_id` safety (all edges/pins/cross-references keyed by the sequential record index `idx` — duplicates occur in 10/22 real samples). Pin-to-pin abutment (coincident component pins with no wire, 57 corpus points) now resolves.
- **Centralized Export Layer (`export.py`):** `csv_safe_cell()`, BOM CSV, PLC I/O CSV, project JSON, and ST listing shared by the CLI and the HTML dossier.
- **Dossier & CLI Integration:** `PLC I/O` tab now shows terminal / direction / field device / pneumatic link / logic usage plus a Boolean/ST equations panel and the pneumatic cross-reference table; `Lint` tab shows severity-badged parse and rule findings with EN/ES localized messages; `Export` tab adds `plc_io.csv` and `logic.st`. `open-cimu inspect` (human and `--json`) surfaces `equations`, `plc_io`, and lint.
- **Verification corpus (22 local samples, gitignored):** 198/198 coils solved, 129 mapped PLC inputs, 64 mapped PLC outputs, 138 cylinder links, 0 false-positive `logic_input_unwired_on_plc`.

### Changed
- Strict single-responsibility module split with one-way data flow (`parser -> netlist -> analysis -> model -> render/export`); `render_html.py` is now a thin presentation layer (enforced by test).

## [0.1.0] - 2026-12-29

### Added
- **C1.1 — Core Parser & Netlist:** Clean-room CADe_SIMU stream pipeline: cp1252 single-line decode, `CADe_SIMU*` magic sniffing for both `.cad` and extensionless files, recursive `.zip` wrapper traversal (`MAX_ZIP_DEPTH = 3`, shared cumulative decompressed budget), exact variable-length record tokenizer (25-token standard records, 26-token pneumatic `10500`/`10501` records with 9 flags), trailer sheet size + title-block metadata, and a catalog of 30 verified `type_code`s with graceful unmapped-code fallback preserving geometry, labels, and nets.
- **Union-Find Electrical Netlist:** Netlist extraction over wire endpoints, junction dots, and component pin geometry (family-aware pin anchors) with file-declared `net1`/`net2` ids as a secondary cross-check; recovers un-simulated gate-to-coil wires carrying `net_id = 0` and lints declared-id merges/splits.
- **Bounded Resource Limits:** `limits.py` with `MAX_FILE_BYTES`, `MAX_RECORDS`, `MAX_ZIP_DEPTH = 3`, `MAX_ZIP_TOTAL_BYTES`, and `LimitExceededError` enforced across detection and parsing.
- **Theme-Aware SVG Schematics:** Full-sheet schematics on real sheet dimensions using component `(x, y)` / `(bx, by, w, h)` geometry, color-coded power rails and wires, IEC 60617 glyphs for all 30 mapped codes (contacts, NC contacts, coils, S/R coils, TON, AND/OR, pushbuttons, limit switches, solenoids, pilot lamps, AC motor, single/double-acting pneumatic cylinders, LOGO!/S7-1200 modules), labeled bounding-box fallbacks for unmapped codes, and Dark/Light ISA-101 `--svg-*` CSS tokens.
- **ISA-101.01 HTML Dossier:** Standalone single-file dossier with `Schematics`, `Components (BOM)`, `Netlist / Wires`, `PLC I/O`, `Lint`, and `Export` tabs, Dark/Light theme toggle, `EN | ES` language toggle, CSP meta header, and CSV formula neutralization (`csv_safe_cell()`) in CLI and in-browser exports.
- **CLI:** `open-cimu --version`, `open-cimu inspect <path> [--json]`, `open-cimu report <path> -o <out.html> [--json-out ...] [--csv-out ...]`.
- **Tests & Sample Runner:** Synthetic English-only pytest suite (detection, 25/26-token records, union-find netlist, SVG, HTML dossier, CSV neutralization, ZIP depth/budget limits) plus a pure-stdlib `ProcessPoolExecutor` corpus runner (`scripts/test_samples.py -j/--workers`) for the gitignored local `Samples/` directory.
- **Docs:** Bilingual `README.md` / `README.es.md` with the standard four-block disclaimers, `CHANGELOG.md`, `AGENTS.md`, `docs/TODO.md`, `docs/CADESIMU_FORMAT.md`, and the locked byte-for-byte `docs/design_guidelines.md` shared with the sibling inspector ecosystem.
