"""Bounded resource limits for open-cimu (zip bombs, huge corpora, runaway records).

Every untrusted input path funnels through these constants so a hostile archive
can never exhaust memory or CPU on the analyst's machine.
"""

from __future__ import annotations

# Maximum size of a single candidate CADe_SIMU stream accepted for parsing.
MAX_FILE_BYTES = 8 * 1024 * 1024  # 8 MiB

# Maximum number of component/wire records parsed from a single stream.
MAX_RECORDS = 20_000

# Maximum nesting depth of wrapper .zip archives (outer zip == depth 1).
MAX_ZIP_DEPTH = 3

# Shared cumulative decompressed-byte budget across an entire zip traversal
# (all nesting levels combined, including nested-zip member reads).
MAX_ZIP_TOTAL_BYTES = 64 * 1024 * 1024  # 64 MiB


class LimitExceededError(Exception):
    """Raised when an untrusted input exceeds one of the bounded resource limits."""

    def __init__(self, limit_name: str, value: int, limit: int) -> None:
        self.limit_name = limit_name
        self.value = value
        self.limit = limit
        super().__init__(
            f"resource limit exceeded: {limit_name} value {value} > limit {limit}"
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "limit_name": self.limit_name,
            "value": self.value,
            "limit": self.limit,
        }


__all__ = [
    "MAX_FILE_BYTES",
    "MAX_RECORDS",
    "MAX_ZIP_DEPTH",
    "MAX_ZIP_TOTAL_BYTES",
    "LimitExceededError",
]
