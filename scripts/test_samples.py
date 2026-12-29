"""Parallel local sample-corpus runner for open-cimu (pure stdlib).

Walks ``Samples/`` (gitignored, never committed) for CADe_SIMU files
(``.cad`` or extensionless) and ``.zip`` wrappers, parses each one with the
full detector + parser + netlist pipeline, and reports per-file results.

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

from open_cimu.detector import find_cad_streams
from open_cimu.limits import LimitExceededError
from open_cimu.parser_cad import parse_stream

_DEFAULT_DIRS = ("Samples",)


def run_one(path: Path) -> dict[str, object]:
    """Parse a single sample file; never raises (returns a result record)."""
    started = time.monotonic()
    try:
        streams = find_cad_streams(path)
        results = [parse_stream(s.display_name, s.data) for s in streams]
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
            "errors": sum(c["findings_error"] for c in counts),
            "warnings": sum(c["findings_warning"] for c in counts),
            "infos": sum(c["findings_info"] for c in counts),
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
            files.extend(sorted(p for p in root.rglob("*") if p.is_file()))
    if not files:
        print("no sample files found")
        return 0

    workers = max(1, min(args.workers, len(files)))
    print(f"running {len(files)} sample files with {workers} workers...")
    ok = fail = limit = 0
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for result in pool.map(run_one, files):
            status = result["status"]
            if status == "ok":
                ok += 1
                print(
                    f"  OK    {result['path']}: {result['sheets']} sheet(s), "
                    f"{result['records']} records, {result['components']} components, "
                    f"{result['wires']} wires, {result['nets']} nets, "
                    f"{result['unmapped']} unmapped, "
                    f"E/W/I={result['errors']}/{result['warnings']}/{result['infos']} "
                    f"({result['elapsed']}s)"
                )
            elif status == "limit":
                limit += 1
                print(f"  LIMIT {result['path']}: {result['error']}")
            else:
                fail += 1
                print(f"  FAIL  {result['path']}: {result['error']}")

    print(f"\nsummary: {ok} ok, {fail} failed, {limit} limit-exceeded of {len(files)}")
    return 1 if (fail or limit) else 0


if __name__ == "__main__":
    raise SystemExit(main())
