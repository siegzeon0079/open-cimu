"""Build a static GitHub Pages showcase site with synthetic English-only demos.

Pure stdlib only: loads synthetic CADe_SIMU streams from ``pages_demos.py``,
runs them through the normal analysis + HTML dossier pipeline, and writes the
ISA-101 shell (`index.html`, local CSS/JS, `.nojekyll`, `demos/*.html`, and a
`wheels/open_cimu-<version>-py3-none-any.whl` packaged with stdlib `zipfile`
alone). The shell has a lazy client-side Pyodide drop zone: the CDN runtime
is fetched only when a user actually drops or selects a local `.cad` /
extensionless `CADe_SIMU*` / `.zip` file, which is then parsed fully in the
browser (the local wheel is unpacked into the Pyodide FS) and rendered into the
viewer through a Blob-URL iframe — zero CDN requests on initial page load.
Never reads local sample corpora.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html as html_mod
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
SCRIPTS = ROOT / "scripts"
for path in (SRC, SCRIPTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from pages_demos import DEMOS

from open_cimu import __version__
from open_cimu.analysis import analyze_dossier
from open_cimu.parser_cad import parse_stream
from open_cimu.render_html import render_dossier_html


def _render_shell_assets(demos_meta: list[dict[str, str]]) -> tuple[str, str, str]:
    options = "\n".join(
        f'<option value="demos/{html_mod.escape(d["file"])}"'
        f'{" selected" if index == 0 else ""}>'
        f'{html_mod.escape(d["label"])} ({html_mod.escape(d["source"])})</option>'
        for index, d in enumerate(demos_meta)
    )
    first_src = f"demos/{demos_meta[0]['file']}"
    # Cache-busting keeps demos and the wheel in step with the package version.
    first_embed_src = f"{first_src}?embed=1&v={__version__}"
    version = html_mod.escape(__version__)
    meta_json = json.dumps(demos_meta, ensure_ascii=False).replace("<", "\\u003c")
    wheel_url = f"./wheels/open_cimu-{__version__}-py3-none-any.whl?v={__version__}"
    py_bootstrap = json.dumps(
        "import os, sys, zipfile\n"
        "zipfile.ZipFile('/tmp/open_cimu.whl').extractall('/tmp/pylibs')\n"
        "sys.path.insert(0, '/tmp/pylibs')\n"
        "from open_cimu.analysis import analyze_streams\n"
        "from open_cimu.detector import find_cad_streams\n"
        "from open_cimu.render_html import render_dossier_html\n"
        "def _cimu_report(path, display):\n"
        "    streams = find_cad_streams(path)\n"
        "    return render_dossier_html(analyze_streams(streams), display)\n"
    )
    web_dir = ROOT / "web"
    shell = (web_dir / "index.html").read_text(encoding="utf-8")
    pages_js = (web_dir / "js" / "pages.js").read_text(encoding="utf-8")
    pages_css = (web_dir / "styles" / "pages.css").read_text(encoding="utf-8")
    for placeholder, value in (
        ("__VERSION__", version),
        ("__DEMO_OPTIONS__", options),
        ("__FIRST_EMBED_SRC__", first_embed_src),
        ("__DEMO_META_JSON__", meta_json),
    ):
        shell = shell.replace(placeholder, value)
    for placeholder, value in (
        ("__VERSION__", version),
        ("__WHEEL_URL__", wheel_url),
        ("__FIRST_SRC__", first_src),
        ("__PY_BOOTSTRAP__", py_bootstrap),
    ):
        pages_js = pages_js.replace(placeholder, value)
    return shell, pages_css, pages_js


def _render_shell(demos_meta: list[dict[str, str]]) -> str:
    return _render_shell_assets(demos_meta)[0]


def build_wheel(out_dir: Path) -> Path:
    """Build `wheels/open_cimu-<version>-py3-none-any.whl` with stdlib only.

    Packages ``src/open_cimu/**/*.py`` (plus ``assets/*.css`` / ``assets/*.js``)
    and a valid ``*.dist-info`` (``METADATA``, ``WHEEL``, ``RECORD`` with
    SHA-256 digests). Zero external build tools are required, so CI and local
    runs always succeed; the wheel is what the lazy Pyodide drop zone unpacks
    into its in-browser filesystem.
    """
    dist = f"open_cimu-{__version__}"
    wheels_dir = out_dir / "wheels"
    wheels_dir.mkdir(parents=True, exist_ok=True)
    wheel_path = wheels_dir / f"{dist}-py3-none-any.whl"

    package_root = SRC / "open_cimu"
    entries: list[tuple[str, bytes]] = []
    for p in sorted(package_root.rglob("*.py")):
        if "__pycache__" in p.parts:
            continue
        entries.append((f"open_cimu/{p.relative_to(package_root).as_posix()}", p.read_bytes()))
    for pattern in ("*.css", "*.js"):
        for p in sorted((package_root / "assets").glob(pattern)):
            entries.append((f"open_cimu/assets/{p.name}", p.read_bytes()))

    metadata = (
        "Metadata-Version: 2.1\n"
        "Name: open-cimu\n"
        f"Version: {__version__}\n"
        "Summary: Pure-Python offline inspector & ISA-101 visualizer for "
        "CADe_SIMU (.cad / extensionless) schematics and PLC projects\n"
        "License: MIT\n"
        "Requires-Python: >=3.11\n"
    )
    wheel_meta = (
        "Wheel-Version: 1.0\n"
        "Generator: open-cimu (scripts/build_pages.py)\n"
        "Root-Is-Purelib: true\n"
        "Tag: py3-none-any\n"
    )
    entries.append((f"{dist}.dist-info/METADATA", metadata.encode("utf-8")))
    entries.append((f"{dist}.dist-info/WHEEL", wheel_meta.encode("utf-8")))

    record_rows = []
    for arcname, data in entries:
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=")
        record_rows.append(f"{arcname},sha256={digest.decode('ascii')},{len(data)}")
    record_rows.append(f"{dist}.dist-info/RECORD,,")
    entries.append((f"{dist}.dist-info/RECORD", ("\n".join(record_rows) + "\n").encode("utf-8")))

    with zipfile.ZipFile(wheel_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for arcname, data in entries:
            info = zipfile.ZipInfo(arcname, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, data)
    return wheel_path


def build_site(out_dir: Path) -> list[Path]:
    """Generate `.nojekyll`, demo dossiers, web assets, and the wheel."""
    demos_dir = out_dir / "demos"
    demos_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    nojekyll = out_dir / ".nojekyll"
    nojekyll.write_text("", encoding="utf-8")
    written.append(nojekyll)

    demos_meta: list[dict[str, str]] = []
    for source_name, filename, label, builder in DEMOS:
        stream = builder()
        dossier = analyze_dossier(parse_stream(source_name, stream))
        html_text = render_dossier_html([dossier], source_name)
        dest = demos_dir / filename
        dest.write_text(html_text, encoding="utf-8")
        written.append(dest)
        demos_meta.append({"source": source_name, "file": filename, "label": label})

    shell, pages_css, pages_js = _render_shell_assets(demos_meta)
    index_path = out_dir / "index.html"
    index_path.write_text(shell, encoding="utf-8")
    written.append(index_path)
    for relative, content in (
        (Path("styles/pages.css"), pages_css),
        (Path("js/pages.js"), pages_js),
    ):
        asset_path = out_dir / relative
        asset_path.parent.mkdir(parents=True, exist_ok=True)
        asset_path.write_text(content, encoding="utf-8")
        written.append(asset_path)

    written.append(build_wheel(out_dir))
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the open-cimu GitHub Pages site.")
    parser.add_argument("--out", default="site", help="output directory (default: site)")
    args = parser.parse_args(argv)
    written = build_site(Path(args.out))
    print(f"built {len(written)} files in {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
