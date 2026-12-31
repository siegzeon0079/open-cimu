"""GitHub Pages static site builder tests."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from open_cimu import __version__

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "build_pages.py"
WHEEL = f"open_cimu-{__version__}-py3-none-any.whl"


def _build_site(tmp_path: Path) -> tuple[Path, str]:
    out_dir = tmp_path / "site"
    res = subprocess.run(
        [sys.executable, str(SCRIPT), "--out", str(out_dir)],
        capture_output=True,
        text=True,
        check=True,
    )
    return out_dir, res.stdout


def test_build_pages_generates_synthetic_site(tmp_path: Path) -> None:
    out_dir, stdout = _build_site(tmp_path)
    assert "built 7 files" in stdout

    assert (out_dir / ".nojekyll").exists()
    index = (out_dir / "index.html").read_text(encoding="utf-8")
    pages_js = (out_dir / "js" / "pages.js").read_text(encoding="utf-8")
    pages_css = (out_dir / "styles" / "pages.css").read_text(encoding="utf-8")
    shell_source = index + pages_js
    assert (out_dir / "js" / "pages.js").is_file()
    assert (out_dir / "styles" / "pages.css").is_file()
    assert '<script src="./js/pages.js" defer></script>' in index
    assert '<link rel="stylesheet" href="./styles/pages.css">' in index
    assert "<style>" not in index
    assert "<script>" not in index
    assert index.count("<script") == 2
    # Blob dossier iframes inherit the parent CSP, so their inline runtime needs this allowance.
    assert "script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' https://cdn.jsdelivr.net" in index
    assert len(index.splitlines()) <= 200
    assert "box-sizing:border-box" in pages_css
    assert __version__ in index
    assert 'id="demo-select"' in index
    assert "Demo_Latch_LOGO.cad" in index
    assert "Demo_Two_Cylinder_AB.cad" in index
    assert "Samples/" not in index
    assert "/home/" not in index
    assert "innerHTML" not in index
    assert "srcdoc" not in index
    assert 'data-theme="light"' in index
    # Cache-busting on the first iframe load and on every demo switch.
    assert "?embed=1" in shell_source
    assert f"?embed=1&v={__version__}" in index
    assert '?embed=1&v=" + VERSION' in shell_source
    assert "open-cimu-theme" in shell_source
    assert "open-cimu-lang" in shell_source
    assert "open-cimu-export" in shell_source
    # Outer shell shares localStorage keys with dossier.js.
    assert '"cimu-theme"' in shell_source
    assert '"cimu-lang"' in shell_source
    assert "cimu-shell-theme" not in shell_source
    assert "cimu-shell-lang" not in shell_source
    # First loaded demo is pre-selected; disabled placeholder is not.
    demo_select = index.split('id="demo-select"', 1)[1].split("</select>", 1)[0]
    assert '<option value="" disabled' in demo_select
    assert "selected disabled" not in demo_select
    assert demo_select.count(" selected") == 1
    assert '<option value="demos/demo_latch_logo.html" selected>' in demo_select
    assert 'id="export-select"' in index
    assert "postMessage" in shell_source
    # Blob-URL iframe rendering (never iframe.srcdoc).
    assert "URL.createObjectURL" in shell_source
    assert "URL.revokeObjectURL" in shell_source
    assert 'new Blob([prepareEmbeddedHtml(html)], { type: "text/html" })' in shell_source
    assert "viewer.src = blobUrl;" in shell_source
    assert 'blobUrl + "?embed=1"' not in shell_source
    # File parsing and demo switches invalidate stale async completions; every
    # successfully written upload is removed from Pyodide FS after parsing.
    assert "var loadSeq = 0;" in shell_source
    assert "var seq = ++loadSeq;" in shell_source
    assert "loadSeq += 1;" in shell_source
    assert "if (seq !== loadSeq) return;" in shell_source
    assert "py.FS.unlink(path);" in shell_source
    assert "finally {" in shell_source
    # Classic | Compact layout toggle shares the dossier storage key and syncs
    # the iframe through the same postMessage channel as theme/lang.
    assert '"cimu-layout"' in shell_source
    assert "open-cimu-layout" in shell_source
    assert 'id="layout-classic"' in index
    assert 'id="layout-compact"' in index
    # Lazy Pyodide loader + versioned local wheel URL.
    assert "https://cdn.jsdelivr.net/pyodide/v0.27.3/full/pyodide.js" in shell_source
    assert f"./wheels/{WHEEL}?v={__version__}" in shell_source
    assert "find_cad_streams" in shell_source
    assert "analyze_streams" in shell_source
    # Interactive drop zone: no restrictive accept= that would hide
    # extensionless CADe_SIMU files in Linux/Windows file pickers.
    assert 'id="drop-zone"' in index
    assert '<input id="file-input" type="file" hidden>' in index
    assert "accept=" not in index
    assert (
        "Drop a .cad, extensionless CADe_SIMU*, or .zip archive here, or click to select"
        in shell_source
    )

    for name in ("demo_latch_logo.html", "demo_two_cylinder_ab.html"):
        demo_path = out_dir / "demos" / name
        assert demo_path.exists()
        text = demo_path.read_text(encoding="utf-8")
        assert len(text) > 1000
        assert __version__ in text
        assert "Samples/" not in text
        assert "/home/" not in text
        assert "innerHTML" not in text
        assert "html.embedded" in text
        assert "Lint Warnings" not in text
        assert "Lint Info" not in text


def test_build_pages_external_script_is_valid_javascript(tmp_path: Path) -> None:
    out_dir, _ = _build_site(tmp_path)
    index = (out_dir / "index.html").read_text(encoding="utf-8")
    pages_js = (out_dir / "js" / "pages.js").read_text(encoding="utf-8")

    # Pure-Python guard: the Pyodide bootstrap must be a single escaped JS
    # string literal, never broken by raw newlines.
    marker = '"import os, sys, zipfile'
    assert marker in pages_js
    assert f"{marker}\n" not in pages_js
    assert f"{marker}\\n" in pages_js
    assert '<script src="./js/pages.js" defer></script>' in index

    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    script_path = tmp_path / "pages.js"
    script_path.write_text(pages_js, encoding="utf-8")
    res = subprocess.run(
        [node, "--check", str(script_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr


def test_local_upload_embeds_with_current_shell_state(tmp_path: Path) -> None:
    out_dir, _ = _build_site(tmp_path)
    pages_js = (out_dir / "js" / "pages.js").read_text(encoding="utf-8")

    assert "function prepareEmbeddedHtml(html)" in pages_js
    assert 'data-embed="1"' in pages_js
    assert """'" data-theme="' + currentTheme()""" in pages_js
    assert """'" data-layout="' + currentLayout()""" in pages_js
    assert """lang="' + lang""" in pages_js
    assert "new Blob([prepareEmbeddedHtml(html)]" in pages_js
    load_handler = pages_js.split('viewer.addEventListener("load"', 1)[1].split("});", 1)[0]
    assert "syncThemeToIframe(currentTheme())" in load_handler
    assert "syncLangToIframe(lang)" in load_handler
    assert "syncLayoutToIframe(currentLayout())" in load_handler


def test_build_pages_wheel_is_valid_stdlib_package(tmp_path: Path) -> None:
    out_dir, _ = _build_site(tmp_path)
    wheel_path = out_dir / "wheels" / WHEEL
    assert wheel_path.exists()

    dist_info = f"open_cimu-{__version__}.dist-info"
    with zipfile.ZipFile(wheel_path) as zf:
        names = set(zf.namelist())
        assert zf.testzip() is None
        assert "open_cimu/__init__.py" in names
        assert "open_cimu/assets/dossier.css" in names
        package_root = SCRIPT.parent.parent / "src" / "open_cimu"
        expected_modules = {
            f"open_cimu/{path.relative_to(package_root).as_posix()}"
            for path in package_root.rglob("*.py")
        }
        expected_assets = {
            f"open_cimu/assets/{path.name}"
            for path in (package_root / "assets").iterdir()
            if path.is_file() and path.suffix in {".css", ".js"}
        }
        assert expected_modules <= names
        assert expected_assets <= names
        assert f"{dist_info}/WHEEL" in names
        assert f"{dist_info}/METADATA" in names
        assert f"{dist_info}/RECORD" in names
        assert "open_cimu/render_html.py" in names
        # RECORD must cover exactly the packaged members.
        record = zf.read(f"{dist_info}/RECORD").decode("utf-8")
        rows = {line.split(",")[0] for line in record.splitlines() if line}
        assert rows == names

    # The wheel must import cleanly straight from the zip (zipimport path).
    env = {**os.environ, "PYTHONPATH": str(wheel_path)}
    res = subprocess.run(
        [sys.executable, "-c", "import open_cimu; print(open_cimu.__version__)"],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    assert res.stdout.strip() == __version__
