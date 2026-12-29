# TODO / Roadmap

## v0.1.x (C1.x — Core)

- [x] C1.1 — Core parser, netlist, SVG schematics, HTML dossier, CLI, tests, docs.
- [x] C1.2 — Multi-sheet projects: several `CADe_SIMU` streams in one `.zip` dossier
      with a per-sheet selector, cross-sheet net prefixing, and multi-sheet exports.
- [x] C1.3 — Modular Ladder/FBD rung Boolean/ST solver, PLC I/O + pneumatic
      cross-reference, and rule-based lint engine (7 rules).
- [x] C1.4 — Pneumatic sequence-of-motion (A+/A-) summary tables from the
      solved equations and cylinder links.

## v0.2.x (C2 — Analysis)

- [ ] C2.1 — Lint rules: floating pins, shorted coils, rails without loads,
      duplicate labels, address collisions.
- [ ] C2.2 — Cross-reference table (label -> nets -> connected components).
- [ ] C2.3 — BOM grouping by type code with aggregate counts and tag lists.

## v0.3.x (C3 — Interop)

- [ ] C3.1 — IEC 61131-3 LAD/FBD SVG lowering of the ladder subset into the shared
      sibling visualizer contract (`docs/design_guidelines.md` Section 3).
- [ ] C3.2 — PLCopen XML export sketch for the supported ladder subset.
- [ ] C3.3 — Optional interactive client-side simulation (browser-only, Pyodide).

## Standing Rules

- Pure stdlib, zero runtime dependencies, Python `>=3.11`.
- Never commit `Samples/` or real corpus filenames.
- Extend the type-code catalog only with verified codes.
