"""open-cimu command line interface (pure stdlib argparse)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from open_cimu import __version__
from open_cimu.detector import find_cad_streams
from open_cimu.limits import LimitExceededError
from open_cimu.parser_cad import parse_stream
from open_cimu.render_html import export_csv, render_dossier_html


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="open-cimu",
        description=(
            "Clean-room offline inspector for CADe_SIMU (.cad / extensionless) "
            "schematics and PLC projects."
        ),
    )
    parser.add_argument("--version", action="version", version=f"open-cimu {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_inspect = sub.add_parser("inspect", help="inspect a CADe_SIMU file or zip wrapper")
    p_inspect.add_argument("path", help="path to a .cad / extensionless file or .zip wrapper")
    p_inspect.add_argument(
        "--json", action="store_true", help="emit the full project dossier as JSON"
    )

    p_report = sub.add_parser("report", help="render a standalone ISA-101 HTML dossier")
    p_report.add_argument("path", help="path to a .cad / extensionless file or .zip wrapper")
    p_report.add_argument("-o", "--out", required=True, help="output .html dossier path")
    p_report.add_argument("--json-out", help="optional project JSON export path")
    p_report.add_argument("--csv-out", help="optional BOM CSV export path")
    return parser


def load_dossiers(path: str) -> list:
    """Detect + parse every CADe_SIMU stream reachable from ``path``."""
    streams = find_cad_streams(path)
    return [parse_stream(s.display_name, s.data) for s in streams]


def _print_summary(dossier) -> None:
    counts = dossier.summary_counts()
    print(f"source: {dossier.source}")
    print(
        f"sheet: {counts['sheet_width']:.0f} x {counts['sheet_height']:.0f} units"
        f"  title: {dossier.sheet.titleblock.get('title') or '-'}"
        f"  date: {dossier.sheet.titleblock.get('date') or '-'}"
    )
    print(
        f"records: {counts['records']}  components: {counts['components']}  "
        f"wires: {counts['wires']}  junctions: {counts['junctions']}  nets: {counts['nets']}"
    )
    print(
        f"plc modules: {counts['plc_modules']}  pneumatic cylinders: "
        f"{counts['pneumatic_cylinders']}  unmapped codes: {counts['unmapped_type_codes']}"
    )
    print(
        f"findings: {counts['findings_error']} errors / "
        f"{counts['findings_warning']} warnings / {counts['findings_info']} info"
    )
    for family, count in sorted(counts["by_family"].items()):
        print(f"  {family:<12} {count}")
    for finding in dossier.findings:
        print(f"  [{finding.severity}] {finding.code}: {finding.message}")


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        dossiers = load_dossiers(args.path)
    except LimitExceededError as exc:
        print(f"open-cimu: resource limit exceeded: {exc}", file=sys.stderr)
        return 2
    except (ValueError, OSError) as exc:
        print(f"open-cimu: {exc}", file=sys.stderr)
        return 1

    if args.command == "inspect":
        if args.json:
            payload = [d.to_dict() for d in dossiers]
            print(json.dumps(payload if len(payload) > 1 else payload[0], indent=2))
        else:
            for dossier in dossiers:
                _print_summary(dossier)
        return 0

    if args.command == "report":
        out = Path(args.out)
        html_text = render_dossier_html(dossiers, Path(args.path).name)
        out.write_text(html_text, encoding="utf-8")
        print(f"wrote {out}")
        if args.json_out:
            json_path = Path(args.json_out)
            merged = [d.to_dict() for d in dossiers]
            json_path.write_text(
                json.dumps(merged if len(merged) > 1 else merged[0], indent=2),
                encoding="utf-8",
            )
            print(f"wrote {json_path}")
        if args.csv_out:
            csv_path = Path(args.csv_out)
            csv_path.write_text(
                "".join(export_csv(d) for d in dossiers), encoding="utf-8"
            )
            print(f"wrote {csv_path}")
        return 0

    parser.error(f"unknown command: {args.command}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
