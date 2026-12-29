"""Magic-sniff detection of CADe_SIMU streams (.cad and extensionless) and zip wrappers.

Accepts:
- Plain files named ``*.cad`` or with NO extension whose bytes start with the
  ``CADe_SIMU`` header magic.
- ``.zip`` wrapper archives (recursively nested up to ``MAX_ZIP_DEPTH = 3``)
  containing candidate members, under a shared cumulative decompressed budget.
"""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from open_cimu.limits import (
    MAX_FILE_BYTES,
    MAX_ZIP_DEPTH,
    MAX_ZIP_TOTAL_BYTES,
    LimitExceededError,
)

CAD_MAGIC = b"CADe_SIMU"
ZIP_SUFFIX = ".zip"


@dataclass
class CadStream:
    """One detected CADe_SIMU byte stream with its provenance chain."""

    name: str
    data: bytes
    origin: tuple[str, ...] = field(default=())

    @property
    def display_name(self) -> str:
        return self.origin[-1] if self.origin else self.name


def is_cade_simu(data: bytes) -> bool:
    """True when ``data`` starts with the CADe_SIMU header magic."""
    return data.startswith(CAD_MAGIC)


def is_candidate_name(name: str) -> bool:
    """True for ``.cad`` files (case-insensitive) and extensionless names."""
    lowered = name.lower()
    if lowered.endswith(ZIP_SUFFIX):
        return False
    return lowered.endswith(".cad") or not Path(lowered).suffix


def _read_member(zf: zipfile.ZipFile, info: zipfile.ZipInfo, budget: _ZipBudget) -> bytes:
    budget.charge(info.file_size, info.filename)
    with zf.open(info) as fh:
        return fh.read(MAX_FILE_BYTES + 1)


class _ZipBudget:
    """Shared cumulative decompressed-byte budget across a whole traversal."""

    def __init__(self) -> None:
        self.used = 0

    def charge(self, size: int, name: str) -> None:
        self.used += size
        if self.used > MAX_ZIP_TOTAL_BYTES:
            raise LimitExceededError(
                "MAX_ZIP_TOTAL_BYTES", self.used, MAX_ZIP_TOTAL_BYTES
            ) from None
        if size > MAX_FILE_BYTES:
            raise LimitExceededError("MAX_FILE_BYTES", size, MAX_FILE_BYTES) from None
        del name  # names are only used for error context (kept out of exceptions)


def _walk_zip(
    data: bytes,
    origin: tuple[str, ...],
    depth: int,
    budget: _ZipBudget,
    out: list[CadStream],
) -> None:
    if depth > MAX_ZIP_DEPTH:
        raise LimitExceededError("MAX_ZIP_DEPTH", depth, MAX_ZIP_DEPTH)
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            member = _read_member(zf, info, budget)
            chain = (*origin, info.filename)
            if info.filename.lower().endswith(ZIP_SUFFIX):
                if not zipfile.is_zipfile(io.BytesIO(member)):
                    continue
                _walk_zip(member, chain, depth + 1, budget, out)
            elif is_candidate_name(info.filename) and is_cade_simu(member):
                out.append(CadStream(name=info.filename, data=member, origin=chain))


def _normalized_member_path(name: str) -> str:
    """Normalized archive member path for deterministic cross-platform ordering."""
    normalized = name.replace("\\", "/")
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return normalized.lstrip("/").lower()


def find_cad_streams(path: str | Path) -> list[CadStream]:
    """Detect and load every CADe_SIMU stream reachable from ``path``.

    ``path`` may be a plain ``.cad``/extensionless file or a ``.zip`` wrapper
    archive (recursive up to ``MAX_ZIP_DEPTH`` with a shared cumulative
    decompressed-byte budget). Streams are returned in deterministic order
    sorted by normalized archive member path. Raises ``LimitExceededError``
    when a bounded resource limit is exceeded and ``ValueError`` when no
    stream is found.
    """
    p = Path(path)
    raw = p.read_bytes()
    if len(raw) > MAX_FILE_BYTES and not zipfile.is_zipfile(io.BytesIO(raw)):
        raise LimitExceededError("MAX_FILE_BYTES", len(raw), MAX_FILE_BYTES)

    if zipfile.is_zipfile(io.BytesIO(raw)):
        streams: list[CadStream] = []
        _walk_zip(raw, (p.name,), 1, _ZipBudget(), streams)
        if not streams:
            raise ValueError(f"no CADe_SIMU stream found inside zip archive: {p.name}")
        streams.sort(key=lambda s: (_normalized_member_path(s.name), s.name))
        return streams

    if not is_candidate_name(p.name):
        raise ValueError(f"unsupported file extension: {p.name!r} (expected .cad or none)")
    if not is_cade_simu(raw):
        raise ValueError(f"not a CADe_SIMU stream (bad magic): {p.name}")
    return [CadStream(name=p.name, data=raw, origin=(p.name,))]


__all__ = [
    "CAD_MAGIC",
    "CadStream",
    "find_cad_streams",
    "is_cade_simu",
    "is_candidate_name",
]
