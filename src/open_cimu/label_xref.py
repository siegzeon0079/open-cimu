"""Pure label cross-reference builder: label -> nets -> connected components.

Strict single-responsibility module: imports only :mod:`open_cimu.model` and
consumes an analyzed :class:`ProjectDossier`. Grouping is by normalized
(lowercase) label; every non-empty label carried by at least one component is
included and the result is sorted deterministically by key.

Net membership is derived from ``dossier.nets`` pin entries (sequential
``idx`` keys). Net ids are 0-indexed — ``0`` is a valid net — so lookups test
``is not None``, never falsiness.
"""

from __future__ import annotations

from open_cimu.model import CadNet, LabelXref, ProjectDossier

# type_code -> summary role (sorted into LabelXref.roles)
ROLE_BY_TYPE_CODE = {
    "10050": "contact",
    "10051": "contact",
    "10060": "coil",
    "10061": "coil",
    "10062": "coil",
    "8000": "field_input",
    "8004": "field_input",
    "8008": "field_input",
    "8012": "field_input",
    "9003": "field_output",
    "9008": "field_output",
    "1002": "motor",
    "10066": "timer",
    "10202": "plc",
    "10203": "plc",
    "10500": "cylinder",
    "10501": "cylinder",
    "10000": "gate",
    "10010": "gate",
}


def _net_display(net: CadNet) -> str:
    """Net display name: ``net.name`` when non-empty, else ``N<net_id>``."""
    return net.name if net.name else f"N{net.net_id}"


def build_label_xref(dossier: ProjectDossier) -> list[LabelXref]:
    """Build the deterministic label cross-reference for one dossier sheet."""
    # Group every non-empty label by its normalized key (components in file
    # order so the first occurrence defines the canonical display casing).
    groups: dict[str, list] = {}
    for comp in dossier.components:
        label = comp.label.strip()
        if not label:
            continue
        groups.setdefault(label.lower(), []).append(comp)

    # Wired-pin membership: component idx -> net indices (from net pins only,
    # so no geometry knowledge is needed in this module).
    idx_nets: dict[int, set[int]] = {}
    for ni, net in enumerate(dossier.nets):
        for p in net.pins:
            idx_nets.setdefault(int(p["idx"]), set()).add(ni)

    # Net index -> other label keys sharing that net
    net_label_keys: dict[int, set[str]] = {}
    for ni, net in enumerate(dossier.nets):
        keys: set[str] = set()
        for p in net.pins:
            label = str(p.get("label", "")).strip()
            if label:
                keys.add(label.lower())
        net_label_keys[ni] = keys

    xref: list[LabelXref] = []
    for key, comps in groups.items():
        comps_sorted = sorted(comps, key=lambda c: c.idx)
        first = comps_sorted[0]
        group_indices = {c.idx for c in comps_sorted}
        touched: set[int] = set()
        for c in comps_sorted:
            touched.update(idx_nets.get(c.idx, ()))
        net_names = sorted({_net_display(dossier.nets[ni]) for ni in touched})
        connected_keys: set[str] = set()
        for ni in touched:
            connected_keys.update(net_label_keys[ni])
        connected_keys.discard(key)
        connected_labels = sorted(
            groups[k][0].label.strip() if k in groups else k for k in connected_keys
        )
        xref.append(
            LabelXref(
                label=first.label.strip(),
                key=key,
                component_count=len(comps_sorted),
                component_indices=sorted(group_indices),
                families=sorted({c.family for c in comps_sorted}),
                type_codes=sorted({c.type_code for c in comps_sorted}),
                nets=net_names,
                connected_labels=connected_labels,
                roles=sorted(
                    {
                        role
                        for c in comps_sorted
                        if (role := ROLE_BY_TYPE_CODE.get(c.type_code)) is not None
                    }
                ),
            )
        )
    xref.sort(key=lambda x: x.key)
    return xref


__all__ = ["ROLE_BY_TYPE_CODE", "build_label_xref"]
