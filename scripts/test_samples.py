"""Parallel local sample-corpus runner for open-cimu (pure stdlib).

Walks ``Samples/`` (gitignored, never committed) for CADe_SIMU files
(``.cad`` or extensionless) and ``.zip`` wrappers, runs each one through the
full detector + parser + netlist + logic solver + PLC cross-reference + lint
pipeline, and reports per-file results.

Usage:
    python scripts/test_samples.py [-j WORKERS] [PATHS...]
"""

from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
_SRC_DIR = _REPO_ROOT / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from open_cimu.analysis import analyze_streams
from open_cimu.detector import find_cad_streams
from open_cimu.limits import LimitExceededError

_DEFAULT_DIRS = ("Samples",)


def run_one(path: Path) -> dict[str, object]:
    """Parse + analyze a single sample file; never raises (returns a result record)."""
    started = time.monotonic()
    try:
        streams = find_cad_streams(path)
        results = analyze_streams(streams)
        elapsed = time.monotonic() - started
        counts = [r.summary_counts() for r in results]
        return {
            "path": str(path),
            "status": "ok",
            "sheets": len(results),
            "records": sum(c["records"] for c in counts),
            "components": sum(c["components"] for c in counts),
            "wires": sum(c["wires"] for c in counts),
            "nets": sum(c["nets"] for c in counts),
            "coils": sum(c["coils"] for c in counts),
            "coils_solved": sum(c["coils_solved"] for c in counts),
            "plc_in": sum(c["plc_inputs_mapped"] for c in counts),
            "plc_out": sum(c["plc_outputs_mapped"] for c in counts),
            "links": sum(c["pneumatic_links"] for c in counts),
            "errors": sum(c["findings_error"] for c in counts),
            "warnings": sum(c["findings_warning"] for c in counts),
            "infos": sum(c["findings_info"] for c in counts),
            "lint_warn": sum(c["lint_warning"] for c in counts),
            "lint_info": sum(c["lint_info"] for c in counts),
            "unwired_input_fp": sum(
                1
                for r in results
                for f in r.lint_findings
                if f.code == "logic_input_unwired_on_plc"
            ),
            "unmapped": sum(c["unmapped_type_codes"] for c in counts),
            "elapsed": round(elapsed, 3),
        }
    except LimitExceededError as exc:
        return {"path": str(path), "status": "limit", "error": str(exc)}
    except Exception as exc:  # noqa: BLE001 - corpus runner must never crash
        return {"path": str(path), "status": "fail", "error": f"{type(exc).__name__}: {exc}"}


def main() -> int:
    ap = argparse.ArgumentParser(description="Parallel local sample corpus runner")
    ap.add_argument("paths", nargs="*", help="files or directories (default: Samples/)")
    ap.add_argument("-j", "--workers", type=int, default=4, help="worker processes")
    args = ap.parse_args()

    roots: list[Path] = []
    if args.paths:
        roots = [Path(p) for p in args.paths]
    else:
        roots = [_REPO_ROOT / d for d in _DEFAULT_DIRS if (_REPO_ROOT / d).is_dir()]
    if not roots:
        print("no sample directories found (Samples/ is local-only and gitignored)")
        return 0

    files: list[Path] = []
    for root in roots:
        if root.is_file():
            files.append(root)
        else:
            files.extend(
                sorted(
                    p
                    for p in root.rglob("*")
                    if p.is_file()
                    and "_review_queue" not in p.parts
                    and (p.suffix == "" or p.suffix.lower() in (".cad", ".zip"))
                )
            )
    if not files:
        print("no sample files found")
        return 0

    workers = max(1, min(args.workers, len(files)))
    print(f"running {len(files)} sample files with {workers} workers...")
    ok = fail = limit = 0
    total_coils = total_solved = total_in = total_out = total_links = 0
    total_fp = 0
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for result in pool.map(run_one, files):
            status = result["status"]
            if status == "ok":
                ok += 1
                total_coils += result["coils"]
                total_solved += result["coils_solved"]
                total_in += result["plc_in"]
                total_out += result["plc_out"]
                total_links += result["links"]
                total_fp += result["unwired_input_fp"]
                print(
                    f"  OK    {result['path']}: {result['sheets']} sheet(s), "
                    f"{result['records']} records, {result['components']} components, "
                    f"{result['nets']} nets, coils {result['coils_solved']}/{result['coils']}, "
                    f"I/O {result['plc_in']}/{result['plc_out']}, "
                    f"links {result['links']}, "
                    f"E/W/I={result['errors']}/{result['warnings']}/{result['infos']}, "
                    f"lint W/I={result['lint_warn']}/{result['lint_info']} "
                    f"({result['elapsed']}s)"
                )
            elif status == "limit":
                limit += 1
                print(f"  LIMIT {result['path']}: {result['error']}")
            else:
                fail += 1
                print(f"  FAIL  {result['path']}: {result['error']}")

    print(
        f"\nsummary: {ok} ok, {fail} failed, {limit} limit-exceeded of {len(files)}; "
        f"coils solved {total_solved}/{total_coils}, "
        f"PLC inputs {total_in}, PLC outputs {total_out}, "
        f"cylinder links {total_links}, "
        f"logic_input_unwired_on_plc {total_fp}"
    )
    return 1 if (fail or limit) else 0


if __name__ == "__main__":
    raise SystemExit(main())
