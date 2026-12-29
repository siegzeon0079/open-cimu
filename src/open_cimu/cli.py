"""open-cimu command line interface (pure stdlib argparse).

Thin shell only: detection + parsing + analysis run through the module
pipeline; rendering and serialization live in ``render_html.py`` /
``render_svg.py`` / ``export.py``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from open_cimu import __version__
from open_cimu.analysis import analyze_streams
from open_cimu.detector import find_cad_streams
from open_cimu.export import export_bundle_json, export_csv, export_plcopen_xml, export_xref_csv
from open_cimu.limits import LimitExceededError
from open_cimu.render_html import render_dossier_html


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
    p_report.add_argument("--xref-csv", help="optional label cross-reference CSV export path")
    p_report.add_argument("--plcopen-out", help="optional PLCopen TC6 0201 XML export path")
    return parser


def load_dossiers(path: str) -> list:
    """Detect + parse + analyze every CADe_SIMU stream reachable from ``path``."""
    streams = find_cad_streams(path)
    return analyze_streams(streams)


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
        f"coils solved: {counts['coils_solved']}/{counts['coils']}  "
        f"PLC I/O mapped: {counts['plc_inputs_mapped']} in / "
        f"{counts['plc_outputs_mapped']} out  "
        f"cylinder links: {counts['pneumatic_links']}"
    )
    if dossier.pneumatic_sequence.notation:
        print(f"pneumatic sequence: {dossier.pneumatic_sequence.notation}")
    print(f"xref labels: {counts['xref_labels']}  bom groups: {counts['bom_groups']}")
    print(
        f"findings: {counts['findings_error']} errors / "
        f"{counts['findings_warning']} warnings / {counts['findings_info']} info  "
        f"lint: {counts['lint_warning']} warnings / {counts['lint_info']} info"
    )
    for family, count in sorted(counts["by_family"].items()):
        print(f"  {family:<12} {count}")
    if dossier.equations:
        print("rung equations (Boolean / ST):")
        for eq in dossier.equations:
            print(f"  {eq.st if eq.solved else f'(* {eq.coil_label}: unsolved rung *)'}")
    for finding in dossier.findings:
        print(f"  [{finding.severity}] {finding.code}: {finding.message}")
    for finding in dossier.lint_findings:
        print(f"  [lint/{finding.severity}] {finding.code}: {finding.message}")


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
            multi = len(dossiers) > 1
            for sidx, dossier in enumerate(dossiers, start=1):
                if multi:
                    print(f"--- sheet {sidx}/{len(dossiers)}: {dossier.source} ---")
                _print_summary(dossier)
        return 0

    if args.command == "report":
        out = Path(args.out)
        html_text = render_dossier_html(dossiers, Path(args.path).name)
        out.write_text(html_text, encoding="utf-8")
        print(f"wrote {out}")
        if args.json_out:
            json_path = Path(args.json_out)
            json_path.write_text(
                export_bundle_json(dossiers, Path(args.path).name), encoding="utf-8"
            )
            print(f"wrote {json_path}")
        if args.csv_out:
            csv_path = Path(args.csv_out)
            csv_path.write_text(export_csv(dossiers), encoding="utf-8")
            print(f"wrote {csv_path}")
        if args.xref_csv:
            xref_path = Path(args.xref_csv)
            xref_path.write_text(export_xref_csv(dossiers), encoding="utf-8")
            print(f"wrote {xref_path}")
        if args.plcopen_out:
            plcopen_path = Path(args.plcopen_out)
            plcopen_text = export_plcopen_xml(
                dossiers,
                project_name=Path(args.path).stem or "open_cimu_export",
                product_version=__version__,
            )
            plcopen_path.write_text(plcopen_text, encoding="utf-8")
            print(f"wrote {plcopen_path}")
        return 0

    parser.error(f"unknown command: {args.command}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
