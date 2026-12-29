"""Hardware PLC I/O and pneumatic cross-reference builder.

Pure module consuming parsed components + netlist + solved equations and
returning ``list[PlcIoChannel]`` and ``list[PneumaticLink]`` (one-way flow:
``parser -> netlist -> analysis``).

- ``10202`` (LOGO!) / ``10203`` (S7-1200) input terminals (``I1..I8`` /
  ``I0.0..I1.5``) are traced through the netlist to connected field inputs
  (``8000``/``8004``/``8008``/``8012``), cross-referenced against Ladder/FBD
  contact usage.
- Output terminals (``Q1..Q4`` relay pairs / ``Q0.0..Q1.1``) are traced to
  field outputs (``9003`` solenoid, ``9008`` lamp, ``1002`` motor) and
  cross-referenced against Ladder/FBD ``=``/``S``/``R`` coil drivers.
- Limit switches (``-a0``, ``-a1``, ...) link to pneumatic cylinders
  (``10500``/``10501`` retracted/extended sensors) and solenoids link to
  cylinder extend (``+``) / retract (``-``) actions, all by case-insensitive
  tag matching. Pneumatic links are device-centric: one link per distinct
  solenoid / limit-switch component.

All references are keyed by the sequential record index (``idx``).
"""

from __future__ import annotations

from open_cimu.model import (
    CadComponent,
    CadNet,
    PlcIoChannel,
    PneumaticLink,
    RungEquation,
)

INPUT_FIELD_FAMILIES = frozenset({"input"})
OUTPUT_FIELD_FAMILIES = frozenset({"output", "motor"})
CYLINDER_CODES = frozenset({"10500", "10501"})


def _norm(tag: str) -> str:
    return tag.strip().lower()


def _term_key(terminal: str) -> tuple:
    """Natural sort key so I2 < I10 and Q0.2 < Q1.0."""
    parts: list[tuple[int, str | int]] = []
    buf = ""
    is_digit = False
    for ch in terminal:
        if ch.isdigit() != is_digit and buf:
            parts.append((0, buf) if is_digit is False else (1, int(buf)))
            buf = ""
        is_digit = ch.isdigit()
        buf += ch
    if buf:
        parts.append((0, buf) if is_digit is False else (1, int(buf)))
    return tuple(parts)


class _XrefIndex:
    """Shared lookup tables over components, nets, and equations."""

    def __init__(
        self,
        components: list[CadComponent],
        nets: list[CadNet],
        equations: list[RungEquation],
    ) -> None:
        self.components = components
        self.nets = nets
        self.equations = equations
        self.comp_by_idx = {c.idx: c for c in components}
        # (plc_idx, terminal) -> {"nets": [net_idx], "pins": [...]}
        self.terminals: dict[tuple[int, str], dict[str, object]] = {}
        for ni, net in enumerate(nets):
            for pin in net.pins:
                if pin.get("family") != "plc":
                    continue
                key = (int(pin["idx"]), str(pin["pin"]))
                entry = self.terminals.setdefault(key, {"nets": [], "pins": []})
                if ni not in entry["nets"]:
                    entry["nets"].append(ni)
                entry["pins"].append(pin)
        # label (normalized) -> [components]
        self.by_label: dict[str, list[CadComponent]] = {}
        for comp in components:
            if comp.label.strip():
                self.by_label.setdefault(_norm(comp.label), []).append(comp)
        # element idx -> equations using it (contacts/gates/timers)
        self.eq_by_element: dict[int, list[RungEquation]] = {}
        for eq in equations:
            for el in eq.elements:
                self.eq_by_element.setdefault(int(el["idx"]), []).append(eq)
        # coil label -> equations
        self.eq_by_coil: dict[str, list[RungEquation]] = {}
        for eq in equations:
            self.eq_by_coil.setdefault(_norm(eq.coil_label), []).append(eq)

    def field_devices(
        self, net_idxs: list[int], families: frozenset[str]
    ) -> list[CadComponent]:
        found: dict[int, CadComponent] = {}
        for ni in net_idxs:
            for pin in self.nets[ni].pins:
                if pin.get("family") in families:
                    idx = int(pin["idx"])
                    comp = self.comp_by_idx.get(idx)
                    if comp is not None:
                        found[idx] = comp
        return [found[k] for k in sorted(found)]

    def plc_pin_on_nets(self, net_idxs: list[int], direction: str) -> str:
        """First PLC terminal name on the given nets matching the direction."""
        for ni in net_idxs:
            for pin in self.nets[ni].pins:
                if pin.get("family") != "plc":
                    continue
                name = str(pin["pin"])
                if direction == "input" and name.startswith("I"):
                    return name
                if direction == "output" and name.startswith("Q"):
                    return name
        return ""

    def gate_drivers_on_nets(self, net_idxs: list[int]) -> list[CadComponent]:
        """Gates/TONs whose OUT/Q pin sits on the given nets."""
        drivers: dict[int, CadComponent] = {}
        for ni in net_idxs:
            for pin in self.nets[ni].pins:
                comp = self.comp_by_idx.get(int(pin["idx"]))
                if comp is None:
                    continue
                if comp.type_code in ("10000", "10010") and pin["pin"] == "OUT" or comp.type_code == "10066" and pin["pin"] == "Q":
                    drivers[comp.idx] = comp
        return [drivers[k] for k in sorted(drivers)]

    def cylinders_for_device(self, tag: str) -> list[tuple[CadComponent, str]]:
        """Cylinders whose extend/retract/limit subfields match ``tag`` (by role)."""
        out: list[tuple[CadComponent, str]] = []
        for comp in self.components:
            if comp.type_code not in CYLINDER_CODES:
                continue
            params = comp.params
            if _norm(params.get("extend_solenoid", "")) == tag:
                out.append((comp, "extend"))
            valve_type = params.get("valve_type", "unknown")
            retract_sol = params.get("retract_solenoid", "")
            has_active_retract = (
                valve_type == "bistable_5_2"
                or (valve_type == "unknown" and bool(retract_sol) and retract_sol != "-A-")
            )
            if has_active_retract and _norm(retract_sol) == tag:
                out.append((comp, "retract"))
            if _norm(params.get("retracted_limit", "")) == tag:
                out.append((comp, "retracted_sensor"))
            if _norm(params.get("extended_limit", "")) == tag:
                out.append((comp, "extended_sensor"))
        return out

    def device_net_idxs(self, comp: CadComponent) -> list[int]:
        """Net indices the device's pins are attached to."""
        idxs: list[int] = []
        for ni, net in enumerate(self.nets):
            for pin in net.pins:
                if int(pin["idx"]) == comp.idx and ni not in idxs:
                    idxs.append(ni)
        return idxs


def _plc_type(comp: CadComponent) -> str:
    return "LOGO!" if comp.type_code == "10202" else "S7-1200"


def _build_channel(
    xref: _XrefIndex,
    plc: CadComponent,
    terminal: str,
    entry: dict[str, object],
) -> PlcIoChannel | None:
    direction = "input" if terminal.startswith("I") else "output"
    if not terminal.startswith(("I", "Q")):
        return None  # power terminals are not I/O channels
    net_idxs = list(entry["nets"])
    families = INPUT_FIELD_FAMILIES if direction == "input" else OUTPUT_FIELD_FAMILIES
    devices = xref.field_devices(net_idxs, families)
    device = devices[0] if devices else None
    net_name = xref.nets[net_idxs[0]].name or f"NET {xref.nets[net_idxs[0]].net_id}"

    channel = PlcIoChannel(
        plc_idx=plc.idx,
        plc_label=plc.label,
        plc_type=_plc_type(plc),
        terminal=terminal,
        direction=direction,
        net=net_name,
        mapped=device is not None,
    )
    if device is not None:
        channel.field_device = device.label
        channel.field_device_type = device.description
        channel.field_device_idx = device.idx

    if direction == "input":
        contacts = [
            c
            for c in xref.by_label.get(_norm(terminal), [])
            if c.type_code in ("10050", "10051")
        ]
        eqs: list[RungEquation] = []
        for contact in contacts:
            eqs.extend(xref.eq_by_element.get(contact.idx, []))
        seen: list[str] = []
        for eq in eqs:
            if eq.st not in seen:
                seen.append(eq.st)
        channel.logic_equations = seen
        if contacts:
            kinds = ", ".join(
                sorted({"NC" if c.type_code == "10051" else "NO" for c in contacts})
            )
            channel.logic_usage = (
                f"contact {terminal} ({kinds}) used in {len(seen)} equation(s)"
            )
        else:
            channel.logic_usage = "not referenced by any Ladder/FBD contact"
    else:
        coil_eqs = xref.eq_by_coil.get(_norm(terminal), [])
        if coil_eqs:
            channel.logic_equations = [eq.st for eq in coil_eqs]
            channel.logic_usage = f"driven by {terminal} coil in {len(coil_eqs)} equation(s)"
        else:
            gate_drivers = xref.gate_drivers_on_nets(net_idxs)
            if gate_drivers:
                eqs = []
                for drv in gate_drivers:
                    for eq in xref.eq_by_element.get(drv.idx, []):
                        if eq.st not in eqs:
                            eqs.append(eq.st)
                channel.logic_equations = eqs
                names = ", ".join(
                    f"{d.description} {d.label or d.idx}" for d in gate_drivers
                )
                channel.logic_usage = f"driven by {names}"
            else:
                channel.logic_usage = "undriven in Ladder/FBD logic"

    if device is not None and device.type_code in ("8012", "9003"):
        cyls = xref.cylinders_for_device(_norm(device.label))
        if cyls:
            channel.pneumatic = ", ".join(
                sorted({c.label or f"CYL{c.idx}" for c, _role in cyls})
            )
    return channel


def _build_pneumatic_link(
    xref: _XrefIndex, device: CadComponent, kind: str
) -> PneumaticLink | None:
    tag = _norm(device.label)
    matches = xref.cylinders_for_device(tag)
    # keep only roles relevant to the device kind
    if kind == "solenoid":
        matches = [(c, r) for c, r in matches if r in ("extend", "retract")]
    else:
        matches = [(c, r) for c, r in matches if r in ("retracted_sensor", "extended_sensor")]
    if not matches:
        return None
    matches.sort(key=lambda cr: (cr[0].idx, cr[1]))
    link = PneumaticLink(
        device_idx=device.idx,
        device_kind=kind,
        device_label=device.label,
        device_type_code=device.type_code,
        cylinders=[
            {
                "idx": c.idx,
                "label": c.label,
                "type_code": c.type_code,
                "role": role,
            }
            for c, role in matches
        ],
    )
    net_idxs = xref.device_net_idxs(device)
    direction = "input" if kind == "limit_switch" else "output"
    link.plc_terminal = xref.plc_pin_on_nets(net_idxs, direction)
    if direction == "input":
        contacts = [
            c
            for c in xref.by_label.get(tag, [])
            if c.type_code in ("10050", "10051")
        ]
        n_eqs = len({eq.st for c in contacts for eq in xref.eq_by_element.get(c.idx, [])})
        link.logic_usage = (
            f"contact {device.label} used in {n_eqs} equation(s)"
            if contacts
            else "not referenced by any Ladder/FBD contact"
        )
    else:
        coil_eqs = xref.eq_by_coil.get(tag, [])
        if coil_eqs:
            link.logic_usage = f"driven by coil in {len(coil_eqs)} equation(s)"
        else:
            gate_drivers = xref.gate_drivers_on_nets(net_idxs)
            if gate_drivers:
                link.logic_usage = f"driven by {'/'.join(d.label or str(d.idx) for d in gate_drivers)}"
            else:
                link.logic_usage = "undriven in Ladder/FBD logic"
    return link


def build_xrefs(
    components: list[CadComponent],
    nets: list[CadNet],
    equations: list[RungEquation],
) -> tuple[list[PlcIoChannel], list[PneumaticLink]]:
    """Build the PLC I/O channel list and the device-centric pneumatic links."""
    xref = _XrefIndex(components, nets, equations)

    channels: list[PlcIoChannel] = []
    for (plc_idx, terminal), entry in xref.terminals.items():
        plc = xref.comp_by_idx.get(plc_idx)
        if plc is None:
            continue
        channel = _build_channel(xref, plc, terminal, entry)
        if channel is not None:
            channels.append(channel)
    channels.sort(
        key=lambda ch: (ch.plc_idx, ch.direction == "output", _term_key(ch.terminal))
    )

    links: list[PneumaticLink] = []
    for comp in sorted(components, key=lambda c: c.idx):
        if comp.type_code == "9003":
            link = _build_pneumatic_link(xref, comp, "solenoid")
        elif comp.type_code == "8012":
            link = _build_pneumatic_link(xref, comp, "limit_switch")
        else:
            link = None
        if link is not None:
            links.append(link)
    return channels, links


__all__ = ["build_xrefs"]
