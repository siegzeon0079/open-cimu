"""BOM grouping tests: aggregation, unlabeled counts, sort order, CSV export."""

from __future__ import annotations

import csv
import io

from open_cimu.bom import build_bom_groups
from open_cimu.export import export_bom_grouped_csv, export_csv
from open_cimu.model import CadComponent, ProjectDossier


def _make_dossier(source: str, components: list[CadComponent]) -> ProjectDossier:
    dossier = ProjectDossier(source=source, components=components)
    dossier.bom_groups = build_bom_groups(dossier)
    return dossier


def test_build_bom_groups_aggregates_and_sorts_deterministically() -> None:
    comps = [
        CadComponent(idx=0, type_code="10060", label="K2", family="coil", description="Relay coil"),
        CadComponent(idx=1, type_code="10060", label="K1", family="coil", description="Relay coil"),
        CadComponent(idx=2, type_code="10060", label="K1", family="coil", description="Relay coil"),
        CadComponent(idx=3, type_code="10050", label="S2", family="contact", description="NO contact"),
        CadComponent(idx=4, type_code="10050", label="", family="contact", description="NO contact"),
        CadComponent(idx=5, type_code="10050", label="   ", family="contact", description="NO contact"),
        CadComponent(idx=6, type_code="10501", label="A", family="pneumatic", description="Double-acting cylinder"),
        CadComponent(idx=7, type_code="10501", label="", family="pneumatic", description=""),
    ]
    dossier = _make_dossier("sheet1.cad", comps)
    groups = dossier.bom_groups

    # Sorted by (-count, type_code): 10050 (3), 10060 (3), 10501 (2)
    assert [(g.type_code, g.count) for g in groups] == [
        ("10050", 3),
        ("10060", 3),
        ("10501", 2),
    ]

    contacts, coils, cylinders = groups
    assert contacts.family == "contact"
    assert contacts.description == "NO contact"
    assert contacts.tags == ["S2"]
    assert contacts.unlabeled_count == 2

    assert coils.family == "coil"
    assert coils.tags == ["K1", "K2"]
    assert coils.unlabeled_count == 0

    assert cylinders.family == "pneumatic"
    assert cylinders.description == "Double-acting cylinder"
    assert cylinders.tags == ["A"]
    assert cylinders.unlabeled_count == 1

    # Summary and to_dict surfaces
    assert dossier.summary_counts()["bom_groups"] == 3
    assert len(dossier.to_dict()["bom_groups"]) == 3


def test_build_bom_groups_fallbacks_when_family_and_description_empty() -> None:
    comps = [
        CadComponent(idx=0, type_code="99999", label="X1", family="", description="", params={"valve_type": "5/2"}),
        CadComponent(idx=1, type_code="99998", label="Y1", family="   ", description=""),
    ]
    groups = build_bom_groups(_make_dossier("fallback.cad", comps))
    by_code = {g.type_code: g for g in groups}

    assert by_code["99999"].family == "unknown"
    assert by_code["99999"].description == "5/2"
    assert by_code["99998"].family == "unknown"
    assert by_code["99998"].description == "unknown"


def test_export_bom_grouped_csv_single_and_multi_sheet() -> None:
    d1 = _make_dossier(
        "s1.cad",
        [
            CadComponent(idx=0, type_code="10060", label="K2", family="coil", description="Coil"),
            CadComponent(idx=1, type_code="10060", label="=SUM(A1:A2)", family="coil", description="Coil"),
            CadComponent(idx=2, type_code="10050", label="", family="contact", description="Contact"),
        ],
    )
    d2 = _make_dossier(
        "s2.cad",
        [
            CadComponent(idx=0, type_code="10501", label="A", family="pneumatic", description="Cylinder"),
        ],
    )

    # Single-sheet: no sheet column, tags joined with "; ", formula neutralized
    single_csv = export_bom_grouped_csv(d1)
    single_rows = list(csv.reader(io.StringIO(single_csv)))
    assert single_rows[0] == ["type_code", "family", "description", "count", "unlabeled_count", "tags"]
    assert single_rows[1][0] == "10060"
    assert single_rows[1][3] == "2"
    assert single_rows[1][4] == "0"
    assert single_rows[1][5] == "'=SUM(A1:A2); K2"
    assert single_rows[2][0] == "10050"
    assert single_rows[2][4] == "1"

    # Multi-sheet: sheet column prepended
    multi_csv = export_bom_grouped_csv([d1, d2])
    multi_rows = list(csv.reader(io.StringIO(multi_csv)))
    assert multi_rows[0] == [
        "sheet", "type_code", "family", "description", "count", "unlabeled_count", "tags",
    ]
    assert multi_rows[1][0] == "s1.cad"
    assert multi_rows[3][0] == "s2.cad"
    assert multi_rows[3][1] == "10501"

    # Existing export_csv() schema remains untouched
    raw_bom_header = next(csv.reader(io.StringIO(export_csv(d1))))
    assert raw_bom_header == [
        "rec_id", "type_code", "label", "family", "description", "x", "y", "net1", "net2",
    ]
