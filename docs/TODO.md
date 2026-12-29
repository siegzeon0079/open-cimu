# TODO / Roadmap

## v0.1.x (C1.x — Core)

- [x] C1.1 — Core parser, netlist, SVG schematics, HTML dossier, CLI, tests, docs.
- [ ] C1.2 — Multi-sheet projects: several `CADe_SIMU` streams in one `.zip` dossier
      with a per-sheet selector and cross-sheet net prefixing.
- [ ] C1.3 — Ladder/FBD rung topology extraction: map contacts/gates/timers/coils
      into Boolean equations with PLC I/O cross-references (terminal names I/Q)
      for the PLC I/O and Lint tabs.
- [ ] C1.4 — Pneumatic circuit extraction: valve-to-cylinder port mapping and
      sequence-of-motion (A+/A-) summary tables.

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
