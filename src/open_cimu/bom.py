"""Pure BOM grouping by component type code (imports only ``model``)."""

from __future__ import annotations

from collections import Counter, defaultdict

from open_cimu.model import BomGroup, CadComponent, ProjectDossier


def _pick_most_common(values: list[str], fallback: str) -> str:
    """Return the most common non-empty value, breaking ties alphabetically."""
    counts = Counter(v for v in values if v)
    if not counts:
        return fallback
    return min(counts.items(), key=lambda item: (-item[1], item[0]))[0]


def _pick_description(comps: list[CadComponent], family: str) -> str:
    """Derive a concise human description from description/params, else family."""
    descriptions = [c.description.strip() for c in comps if c.description.strip()]
    if descriptions:
        return _pick_most_common(descriptions, family)
    for key in ("description", "desc", "valve_type"):
        param_vals = [
            str(c.params.get(key, "")).strip()
            for c in comps
            if str(c.params.get(key, "")).strip()
        ]
        if param_vals:
            return _pick_most_common(param_vals, family)
    return family


def build_bom_groups(dossier: ProjectDossier) -> list[BomGroup]:
    """Group ``dossier.components`` by ``type_code`` sorted by ``(-count, type_code)``."""
    buckets: dict[str, list[CadComponent]] = defaultdict(list)
    for comp in dossier.components:
        buckets[comp.type_code].append(comp)

    groups: list[BomGroup] = []
    for type_code, comps in buckets.items():
        family = _pick_most_common(
            [c.family.strip() for c in comps if c.family.strip()],
            fallback="unknown",
        )
        description = _pick_description(comps, family)
        tags_set: set[str] = set()
        unlabeled_count = 0
        for comp in comps:
            label = comp.label.strip()
            if label:
                tags_set.add(label)
            else:
                unlabeled_count += 1
        groups.append(
            BomGroup(
                type_code=type_code,
                family=family,
                description=description,
                count=len(comps),
                tags=sorted(tags_set),
                unlabeled_count=unlabeled_count,
            )
        )

    groups.sort(key=lambda g: (-g.count, g.type_code))
    return groups


__all__ = ["build_bom_groups"]
