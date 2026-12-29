"""GitHub Pages static site builder tests."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from open_cimu import __version__

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "build_pages.py"


def test_build_pages_generates_synthetic_site(tmp_path: Path) -> None:
    out_dir = tmp_path / "site"
    res = subprocess.run(
        [sys.executable, str(SCRIPT), "--out", str(out_dir)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "built 4 files" in res.stdout

    assert (out_dir / ".nojekyll").exists()
    index = (out_dir / "index.html").read_text(encoding="utf-8")
    assert __version__ in index
    assert 'id="demo-select"' in index
    assert "Demo_Latch_LOGO.cad" in index
    assert "Demo_Two_Cylinder_AB.cad" in index
    assert "Samples/" not in index
    assert "/home/" not in index
    assert "innerHTML" not in index
    assert 'data-theme="light"' in index
    assert "?embed=1" in index
    assert "open-cimu-theme" in index
    assert "open-cimu-lang" in index
    assert "open-cimu-export" in index
    assert 'id="export-select"' in index
    assert "postMessage" in index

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
