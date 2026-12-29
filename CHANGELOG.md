# Changelog

All notable changes to `open-cimu` are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

## [Unreleased]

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
