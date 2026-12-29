"""Bounded resource limits tests."""

from __future__ import annotations

import pytest
from helpers import build_stream, component

from open_cimu.limits import (
    MAX_FILE_BYTES,
    MAX_RECORDS,
    MAX_ZIP_DEPTH,
    MAX_ZIP_TOTAL_BYTES,
    LimitExceededError,
)
from open_cimu.parser_cad import parse_stream


def test_limit_constants_are_bounded() -> None:
    assert MAX_ZIP_DEPTH == 3
    assert 0 < MAX_FILE_BYTES <= 64 * 1024 * 1024
    assert 0 < MAX_RECORDS <= 100_000
    assert MAX_ZIP_TOTAL_BYTES >= MAX_FILE_BYTES


def test_limit_exceeded_error_attributes() -> None:
    exc = LimitExceededError("MAX_RECORDS", 21, 20)
    assert exc.limit_name == "MAX_RECORDS"
    assert exc.value == 21
    assert exc.limit == 20
    assert "MAX_RECORDS" in str(exc)
    assert exc.to_dict() == {"limit_name": "MAX_RECORDS", "value": 21, "limit": 20}


def test_max_records_enforced(monkeypatch: pytest.MonkeyPatch) -> None:
    records = [component(i, "10050", label=f"K{i}") for i in range(6)]
    stream = build_stream(records)
    monkeypatch.setattr("open_cimu.parser_cad.MAX_RECORDS", 5)
    with pytest.raises(LimitExceededError) as excinfo:
        parse_stream("over.cad", stream)
    assert excinfo.value.limit_name == "MAX_RECORDS"
