# AGENTS.md

Guidance for coding agents working on `open-cimu`.

## Runtime & License

- Pure Python `>=3.11`, standard library only — zero runtime dependencies.
- MIT license.
- Distribution package: `open_cimu`; CLI entrypoint: `open-cimu`.

## Hard Safety & Clean-Room Rules

- Never commit real corpus files, `Samples/`, or sample filenames in code, tests, docs, or commit messages (`Samples/` is gitignored).
- Use English-only ASCII identifiers in synthetic demos and tests.
- Never modify `docs/design_guidelines.md`; it is locked byte-for-byte to the sibling repos (`../open-loguito/docs/design_guidelines.md` and siblings).
- Never commit hardcoded local filesystem paths or AI model names in code, docs, changelogs, or commit messages.
- All untrusted input must flow through the bounded limits in `limits.py` (file bytes, record counts, zip depth, cumulative zip budget).
- Every emitted SVG must parse via `xml.etree.ElementTree.fromstring()` and carry explicit numeric `width`, `height`, and `viewBox` attributes.
- Every HTML dossier must carry the CSP meta header and neutralize CSV formula injection (`csv_safe_cell()`).

## CADe_SIMU Format Contract

- The record tokenizer is variable-length: a record starts at `tokens[i]` (`rec_id`), its type token `tokens[i+1]` contains `#`, and it ends at the next token `j >= i+2` containing `#` (`<net2>#<tail_extra>`).
- Standard records are 25 tokens; pneumatic cylinders `10500`/`10501` are 26 tokens (9 flags in `[2..10]`, geometry shifted by one).
- The 135-entry `TYPE_CATALOG` in `parser_cad.py` is verified against the analyzed corpus — extend it only with verified codes, never speculative ones. Unmapped codes must keep the graceful fallback.
- Netlist cross-check semantics: `net1`/`net2` are secondary; union-find geometry is authoritative (un-simulated gate-to-coil wires carry `net_id = 0`).

## Documentation / Reference Guides

- [CADe_SIMU format contract](docs/CADESIMU_FORMAT.md)
- [CADe_SIMU programming guide](docs/CADESIMU_PROGRAMMING_GUIDE.md)
- [Architecture overview](docs/architecture.md)
- [ISA-101 / IEC design guidelines](docs/design_guidelines.md) (locked; do not edit)
- [Roadmap](docs/TODO.md)

## Modularity Contract

- Every `.py`, `.js`, and `.css` file under `src/open_cimu/`, `web/`, and
  `scripts/` must stay at or below 400 lines; `web/index.html` must stay at or
  below 200 lines.
- Keep the standalone dossier self-contained: `render_html.py` concatenates
  its ordered `dossier_*.js` assets into one inline runtime. Keep the Pages
  shell in `web/` assets and load its JavaScript and CSS locally.
- Strict single-responsibility modules with one-way data flow: `parser -> netlist -> analysis -> model -> render/export`.
- Never add analysis or lint logic inside `render_html.py`, `render_svg.py`, or `cli.py` (enforced by `tests/test_html.py::test_renderer_has_no_analysis_logic`).
- New logic blocks (`TOF`, `CTU`, `CTD`, `NOT`, `XOR`) register in `logic_solver.DRIVER_HANDLERS` via `register_driver` — never touch the traversal.
- New lint rules are small independent functions appended to `lint.LINT_RULES`.

## Web/Pages Regression Contracts

- Pages local uploads render into `blob:` iframes, which inherit the parent
  Content-Security-Policy in Chromium. Keep `'unsafe-inline'` alongside
  `'self'` and `'wasm-unsafe-eval'` in `web/index.html` `script-src`, guarded
  by `tests/test_pages.py`; removing it blocks the dossier runtime, leaving a
  blank/0x0 schematic and breaking exports and live theme/layout/language sync
  even when static demos and Python checks pass.
- Embedded dossiers detect `data-embed="1"` or `window.self !== window.top`,
  hide their standalone header controls and hide the sheet selector for one
  sheet. `web/js/pages.js` pre-injects and then live-syncs shell theme, layout,
  and language state.
- Static lint, tests, and site builds do not cover Blob CSP inheritance or
  iframe sync. Changes touching `web/`, `scripts/build_pages.py`, or
  `src/open_cimu/assets/dossier*.js` require a 1280x800 headless Chromium
  check of built-in demos, a real local `.cad` upload through Pyodide into the
  Blob iframe, Dark/Compact/ES plus Light/EN/Classic reset, export download,
  and zero console errors, page errors, CSP violations, failed requests, or
  4xx/5xx responses.

## Git Workflow

- Coding agents must ALWAYS work on a dedicated feature/fix branch (`feat/...`, `fix/...`).
- NEVER edit on, commit to, merge into, or tag `main`.

## Verification Gates

Run these exact commands before finishing changes:

```bash
.venv/bin/ruff check .
.venv/bin/pytest -q
.venv/bin/python3 -m open_cimu --version
git diff --check
```

Optional local corpus check (never commit results or samples):

```bash
.venv/bin/python3 scripts/test_samples.py -j 4
```

Expected corpus baseline (22 local samples): `22/22 ok`, `198/198` coils solved,
`129` mapped PLC inputs, `64` mapped PLC outputs, `136` cylinder links, `0`
false-positive `logic_input_unwired_on_plc`.
