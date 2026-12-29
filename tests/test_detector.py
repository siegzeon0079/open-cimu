"""Detection tests: .cad, extensionless, magic sniffing, zip depth & budget limits."""

from __future__ import annotations

import io
import zipfile

import pytest
from helpers import build_stream, component

import open_cimu.detector as detector_mod
from open_cimu.detector import find_cad_streams, is_cade_simu, is_candidate_name
from open_cimu.limits import LimitExceededError

STREAM = build_stream([component(1, "10050", label="K1")]).encode("cp1252")


def _write(tmp_path, name: str, data: bytes):
    p = tmp_path / name
    p.write_bytes(data)
    return p


def _zip_bytes(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()  # after close: central directory flushed


def test_magic_sniff() -> None:
    assert is_cade_simu(b"CADe_SIMU*1*...")
    assert not is_cade_simu(b"Something else")
    assert not is_cade_simu(b"")


def test_candidate_names() -> None:
    assert is_candidate_name("project.cad")
    assert is_candidate_name("PROJECT.CAD")
    assert is_candidate_name("extensionless_file")
    assert not is_candidate_name("archive.zip")
    assert not is_candidate_name("notes.txt")


def test_detects_dot_cad_file(tmp_path) -> None:
    p = _write(tmp_path, "synthetic.cad", STREAM)
    streams = find_cad_streams(p)
    assert len(streams) == 1
    assert streams[0].data == STREAM


def test_detects_extensionless_file(tmp_path) -> None:
    p = _write(tmp_path, "extensionless_project", STREAM)
    streams = find_cad_streams(p)
    assert len(streams) == 1
    assert streams[0].name == "extensionless_project"


def test_rejects_bad_magic(tmp_path) -> None:
    p = _write(tmp_path, "broken.cad", b"NOT_CADe_SIMU at all")
    with pytest.raises(ValueError, match="bad magic"):
        find_cad_streams(p)


def test_rejects_unsupported_extension(tmp_path) -> None:
    p = _write(tmp_path, "data.txt", STREAM)
    with pytest.raises(ValueError, match="unsupported file extension"):
        find_cad_streams(p)


def test_zip_wrapper_with_mixed_members(tmp_path) -> None:
    inner = _zip_bytes(
        {
            "readme.txt": b"ignore me",
            "diagram.cad": STREAM,
            "plain_project": STREAM,
        }
    )
    p = _write(tmp_path, "bundle.zip", inner)
    streams = find_cad_streams(p)
    assert sorted(s.name for s in streams) == ["diagram.cad", "plain_project"]


def test_zip_recursion_up_to_depth_three(tmp_path) -> None:
    level3 = _zip_bytes({"deep.cad": STREAM})
    level2 = _zip_bytes({"nested.zip": level3})
    level1 = _zip_bytes({"wrapper.zip": level2})
    p = _write(tmp_path, "outer.zip", level1)
    streams = find_cad_streams(p)
    assert len(streams) == 1
    assert streams[0].origin[-1] == "deep.cad"
    assert len(streams[0].origin) == 4  # outer.zip -> wrapper.zip -> nested.zip -> deep.cad


def test_zip_depth_four_raises(tmp_path) -> None:
    level4 = _zip_bytes({"bottom.zip": _zip_bytes({"deep.cad": STREAM})})
    level3 = _zip_bytes({"l3.zip": level4})
    level2 = _zip_bytes({"l2.zip": level3})
    level1 = _zip_bytes({"l1.zip": level2})
    p = _write(tmp_path, "too_deep.zip", level1)
    with pytest.raises(LimitExceededError) as excinfo:
        find_cad_streams(p)
    assert excinfo.value.limit_name == "MAX_ZIP_DEPTH"


def test_zip_cumulative_budget(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(detector_mod, "MAX_ZIP_TOTAL_BYTES", len(STREAM) + 1)
    inner = _zip_bytes(
        {"one.cad": STREAM, "two.cad": STREAM}
    )  # total decompressed = 2x budget
    p = _write(tmp_path, "bomb.zip", inner)
    with pytest.raises(LimitExceededError) as excinfo:
        find_cad_streams(p)
    assert excinfo.value.limit_name == "MAX_ZIP_TOTAL_BYTES"


def test_single_member_over_file_limit(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(detector_mod, "MAX_FILE_BYTES", 16)
    inner = _zip_bytes({"big.cad": STREAM})
    p = _write(tmp_path, "big.zip", inner)
    with pytest.raises(LimitExceededError) as excinfo:
        find_cad_streams(p)
    assert excinfo.value.limit_name == "MAX_FILE_BYTES"


def test_empty_zip_raises(tmp_path) -> None:
    p = _write(tmp_path, "empty.zip", _zip_bytes({"note.txt": b"nothing"}))
    with pytest.raises(ValueError, match="no CADe_SIMU stream"):
        find_cad_streams(p)
