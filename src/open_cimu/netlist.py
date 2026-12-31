"""Union-find electrical netlist extraction over parsed components/wires/junctions.

Focused topology module (one-way flow: ``parser -> netlist -> analysis``):

- Every ``4001`` junction point lying on a wire segment (endpoint OR interior,
  including orthogonal ``x1 == x2`` / ``y1 == y2`` T-joints) is unioned with
  that wire so all T-connections resolve deterministically.
- All graph edges, pins, and cross-references are keyed by the sequential
  record index (``idx``) — ``tokens[0]`` (``rec_id``) is NOT unique in real
  CADe_SIMU files (copy-paste duplicates occur in 10/22 corpus samples).
"""

from __future__ import annotations

from open_cimu.model import CadComponent, CadNet, CadWire, LintFinding
from open_cimu.netlist_pins import (
    AUX_CONTACT_CODES,  # noqa: F401 - compatibility re-export
    CYLINDER_CODES,
    PIN_OFFSETS,
    PLC_CODES,
    PLC_PIN_MAPS,
    RAIL_PIN_NAMES,
    component_pins,
)

# ---------------------------------------------------------------------------
# Union-find
# ---------------------------------------------------------------------------


class _UnionFind:
    __slots__ = ("parent",)

    def __init__(self) -> None:
        self.parent: dict[tuple[float, float], tuple[float, float]] = {}

    def find(self, p: tuple[float, float]) -> tuple[float, float]:
        parent = self.parent
        if p not in parent:
            parent[p] = p
            return p
        root = p
        while parent[root] != root:
            root = parent[root]
        while parent[p] != root:
            parent[p], p = root, parent[p]
        return root

    def union(self, a: tuple[float, float], b: tuple[float, float]) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def _point_on_segment(
    p: tuple[float, float],
    a: tuple[float, float],
    b: tuple[float, float],
    eps: float = 1e-6,
) -> bool:
    """True when point ``p`` lies on the closed segment ``a-b``.

    Covers orthogonal segments (``x1 == x2`` or ``y1 == y2``) and diagonals,
    including degenerate single-point segments (junction dots).
    """
    (px, py), (ax, ay), (bx, by) = p, a, b
    cross = (bx - ax) * (py - ay) - (by - ay) * (px - ax)
    if abs(cross) > eps:
        return False
    dot = (px - ax) * (bx - ax) + (py - ay) * (by - ay)
    seg_len = (bx - ax) ** 2 + (by - ay) ** 2
    if seg_len <= eps:
        return abs(px - ax) <= eps and abs(py - ay) <= eps
    return -eps <= dot <= seg_len + eps


def wires_touching(point: tuple[float, float], wires: list[CadWire]) -> list[CadWire]:
    """All wires whose closed segment contains ``point`` (endpoint or interior)."""
    return [w for w in wires if _point_on_segment(point, (w.x, w.y), (w.x2, w.y2))]


def extract_netlist(
    components: list[CadComponent], wires: list[CadWire]
) -> tuple[list[CadNet], list[LintFinding]]:
    """Union-find netlist over wire endpoints, junctions, and exact pin geometry.

    The file-declared ``net1``/``net2`` ids are used as a secondary cross-check
    because un-simulated gate-to-coil wires can carry ``net_id = 0``. All pins
    and wire references in the resulting :class:`CadNet` objects are keyed by
    the sequential record index (``idx``), never by ``rec_id``.
    """
    uf = _UnionFind()
    wire_list = [w for w in wires if not w.is_junction]
    junctions = [w for w in wires if w.is_junction]

    for w in wire_list:
        uf.union((w.x, w.y), (w.x2, w.y2))

    # Wire-endpoint-on-segment guarantee: real CADe_SIMU buses routinely carry
    # a perpendicular tap whose wire endpoint lands mid-way on the bus with NO
    # explicit 4001 junction record. Union every wire endpoint with every wire
    # whose closed segment contains it (T-joints). Interior-interior crossings
    # still stay separate unless a junction dot is present.
    for w in wire_list:
        for endpoint in ((w.x, w.y), (w.x2, w.y2)):
            for other in wire_list:
                if other is w:
                    continue
                if _point_on_segment(endpoint, (other.x, other.y), (other.x2, other.y2)):
                    uf.union(endpoint, (other.x, other.y))

    # Junction-on-segment guarantee: union every junction point with every wire
    # whose segment contains it (endpoint OR interior), so orthogonal T-joints
    # (a vertical drop landing mid-way on a horizontal bus) resolve
    # deterministically even when the horizontal wire has no explicit endpoint
    # at the crossing point.
    for j in junctions:
        jp = (j.x, j.y)
        for w in wires_touching(jp, wire_list):
            uf.union(jp, (w.x, w.y))

    # pin point -> [(component, pin_name), ...]. A pin participates in the
    # netlist when it touches a wire/junction OR when it coincides with
    # another component pin (CADe_SIMU allows direct pin-to-pin abutment with
    # no connecting wire — 57 such shared points in the corpus).
    all_pins: dict[tuple[float, float], list[tuple[CadComponent, str]]] = {}
    for comp in components:
        for dx, dy, name in component_pins(comp):
            all_pins.setdefault((comp.x + dx, comp.y + dy), []).append((comp, name))
    pin_map: dict[tuple[float, float], list[tuple[CadComponent, str]]] = {}
    for pin, entries in all_pins.items():
        touching = wires_touching(pin, wire_list) or wires_touching(pin, junctions)
        if not touching and len(entries) < 2:
            continue  # truly unconnected pin
        pin_map[pin] = entries
        for w in touching:
            uf.union(pin, (w.x, w.y))

    # Group by root
    groups: dict[tuple[float, float], dict[str, object]] = {}
    for w in wire_list:
        root = uf.find((w.x, w.y))
        group = groups.setdefault(root, {"points": set(), "wires": []})
        group["points"].update({(w.x, w.y), (w.x2, w.y2)})
        group["wires"].append(w)
    for pin, entries in pin_map.items():
        root = uf.find(pin)
        group = groups.setdefault(root, {"points": set(), "wires": []})
        group["points"].add(pin)
        pins = group.setdefault("pins", [])
        for comp, name in entries:
            pins.append(
                {
                    "idx": comp.idx,
                    "rec_id": comp.rec_id,
                    "type_code": comp.type_code,
                    "label": comp.label,
                    "family": comp.family,
                    "pin": name,
                    "point": [pin[0], pin[1]],
                }
            )

    nets: list[CadNet] = []
    findings: list[LintFinding] = []
    for group in groups.values():
        g_wires = group["wires"]
        g_pins = group.get("pins", [])
        declared = sorted({w.net_id for w in g_wires if w.net_id})
        rail = ""
        for pin in g_pins:
            if pin.get("family") == "rail" and pin.get("pin") in RAIL_PIN_NAMES:
                rail = str(pin["pin"])
                break
        if not declared:
            anon = [w for w in g_wires if not w.net_id]
            if anon:
                findings.append(
                    LintFinding(
                        code="CIM005",
                        severity="info",
                        message=(
                            f"{len(anon)} wire(s) with net_id=0 recovered via "
                            "geometry (un-simulated gate-to-coil connection)"
                        ),
                    )
                )
        elif len(declared) > 1:
            findings.append(
                LintFinding(
                    code="CIM003",
                    severity="info",
                    message=(
                        f"geometric net merges declared net ids {declared} "
                        "(junction / shared pin geometry)"
                    ),
                )
            )
        nets.append(
            CadNet(
                net_id=declared[0] if len(declared) == 1 else 0,
                name=rail or (f"N{declared[0]}" if len(declared) == 1 else ""),
                points=sorted(group["points"]),
                wire_idxs=sorted(w.idx for w in g_wires),
                pins=g_pins,
                declared_ids=declared,
                rail=rail,
            )
        )

    # Declared-id split across distinct geometric nets
    declared_groups: dict[int, set[int]] = {}
    for idx, net in enumerate(nets):
        for did in net.declared_ids:
            declared_groups.setdefault(did, set()).add(idx)
    for did, idxs in sorted(declared_groups.items()):
        if len(idxs) > 1:
            findings.append(
                LintFinding(
                    code="CIM004",
                    severity="warning",
                    message=(
                        f"declared net id {did} is split across {len(idxs)} "
                        "disconnected geometric nets"
                    ),
                )
            )

    nets.sort(
        key=lambda n: (
            n.rail == "",
            n.name,
            n.net_id,
            n.points[0] if n.points else (0, 0),
        )
    )
    return nets, findings


def prefix_net_names(dossiers: list) -> None:
    """Deterministically prefix net names by sheet index for multi-sheet projects.

    When ``dossiers`` contains more than one sheet (e.g. several CADe_SIMU
    streams inside one ``.zip``), every named net is prefixed ``S<idx>:``
    (1-based, ``S1:+24V``, ``S2:+24V``, ...). Single-sheet projects keep their
    names untouched (100% backward-compatible). ``CadNet.rail`` semantics are
    intentionally NOT changed (rung solving and wire coloring depend on it).
    """
    if len(dossiers) <= 1:
        return
    for sidx, dossier in enumerate(dossiers, start=1):
        for net in dossier.nets:
            if net.name:
                net.name = f"S{sidx}:{net.name}"


__all__ = [
    "CYLINDER_CODES",
    "PIN_OFFSETS",
    "PLC_CODES",
    "PLC_PIN_MAPS",
    "RAIL_PIN_NAMES",
    "component_pins",
    "extract_netlist",
    "prefix_net_names",
    "wires_touching",
]
