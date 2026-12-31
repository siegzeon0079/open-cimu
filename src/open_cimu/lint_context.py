"""Rule inputs and shared structural lint code sets."""

from __future__ import annotations

from dataclasses import dataclass, field

from open_cimu.model import (
    CadComponent,
    CadNet,
    CadWire,
    PlcIoChannel,
    PneumaticLink,
    RungEquation,
)
from open_cimu.netlist import PLC_CODES, component_pins

RAIL_CODES = frozenset(
    {
        "3000",
        "3001",
        "3002",
        "3003",
        "3004",
        "3005",
        "3007",
        "3008",
        "3009",
        "3010",
        "3011",
        "3012",
        "3013",
        "3014",
    }
)

COIL_AND_LOAD_CODES = frozenset({"10060", "10061", "10062", "9003", "9008", "1002"})

FIELD_DEVICE_CODES = frozenset({"8000", "8004", "8008", "8012", "9003", "9008", "1002"})

UNIQUE_TAG_CODES = frozenset(
    {
        "1002",
        "8000",
        "8004",
        "8008",
        "8012",
        "9003",
        "9008",
        "10066",
        "10202",
        "10203",
        "10500",
        "10501",
    }
)


@dataclass
class LintContext:
    """Everything the rules may inspect — no renderer or CLI access."""

    components: list[CadComponent] = field(default_factory=list)
    wires: list[CadWire] = field(default_factory=list)
    nets: list[CadNet] = field(default_factory=list)
    equations: list[RungEquation] = field(default_factory=list)
    plc_io: list[PlcIoChannel] = field(default_factory=list)
    pneumatic_links: list[PneumaticLink] = field(default_factory=list)

    # -- shared derived lookups (computed once, read-only for rules) --------
    def contacts(self) -> list[CadComponent]:
        return [c for c in self.components if c.type_code in ("10050", "10051")]

    def coils(self) -> list[CadComponent]:
        return [c for c in self.components if c.type_code in ("10060", "10061", "10062")]

    def used_contact_labels(self) -> set[str]:
        """Normalized labels of contacts referenced by any solved equation."""
        used: set[str] = set()
        for eq in self.equations:
            for el in eq.elements:
                if el["role"] in ("contact", "field_input") and el["label"]:
                    used.add(str(el["label"]).strip().lower())
        return used

    def driven_output_labels(self) -> set[str]:
        """Normalized labels of output tags driven by coils or gate nets."""
        driven = {eq.coil_label.strip().lower() for eq in self.equations if eq.solved}
        for ch in self.plc_io:
            if ch.direction == "output" and ch.logic_usage.startswith("driven") and ch.terminal:
                driven.add(ch.terminal.strip().lower())
        return driven

    def plc_input_terminals(self) -> set[str]:
        """Wired input terminal names (normalized) across all PLC modules."""
        return {ch.terminal.strip().lower() for ch in self.plc_io if ch.direction == "input"}

    def plc_output_terminals(self) -> set[str]:
        """Wired output terminal names (normalized) across all PLC modules."""
        return {ch.terminal.strip().lower() for ch in self.plc_io if ch.direction == "output"}

    def module_terminal_names(self, direction: str) -> set[str]:
        """ALL terminal names of the present PLC modules (wired or not)."""
        names: set[str] = set()
        for comp in self.components:
            if comp.type_code not in PLC_CODES:
                continue
            for _dx, _dy, name in component_pins(comp):
                if (
                    direction == "input"
                    and name.startswith("I")
                    or direction == "output"
                    and name.startswith("Q")
                ):
                    names.add(name.lower())
        return names

    def net_by_id(self) -> dict[int, CadNet]:
        """0-based net index -> CadNet.

        The net list index is the authoritative net id used by the structural
        rules: it is 0-indexed, so ``0`` is a VALID net id — never test
        ``if not nid`` on these ids.
        """
        return dict(enumerate(self.nets))

    def pin_to_net(self) -> dict[tuple[int, str], int]:
        """``(component idx, pin name) -> 0-based net index`` for every wired pin.

        Unwired pins (not attached to any net) are simply absent from the map;
        ``0`` is a valid mapped value (first net in the list).
        """
        out: dict[tuple[int, str], int] = {}
        for ni, net in enumerate(self.nets):
            for p in net.pins:
                out.setdefault((int(p["idx"]), str(p["pin"])), ni)
        return out


FLOATING_PIN_SKIP_FAMILIES = frozenset({"graphic", "annotation", "marker", "grafcet", "terminal"})

FLOATING_PIN_SKIP_CODES = frozenset({"20000", "1", "2", "6", "8", "8023"})

PLC_POWER_PIN_NAMES = frozenset({"P1", "P2", "L1", "N", "PE", "L+", "M", "1M", "1L"})
