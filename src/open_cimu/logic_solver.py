"""Modular Ladder/FBD rung Boolean & IEC 61131-3 ST solver.

Pure module consuming parsed components + netlist and returning
``list[RungEquation]`` (one-way flow: ``parser -> netlist -> analysis``).

Traversal semantics (verified against the 22-file corpus):

- Contacts (``10050`` NO, ``10051`` NC) are directed ``L -> R``; FBD gates
  (``10000`` AND, ``10010`` OR) are ``(IN1, IN2) -> OUT``; timers (``10066``
  TON) are ``IN -> Q``; field input devices (``8000``/``8004``/``8008``/
  ``8012``) are directed ``13 -> 14`` (pin 13 is always the +24V side).
- Each coil (``10060`` ``=``, ``10061`` ``S``, ``10062`` ``R``) is solved by
  backtracking strictly Right-to-Left (``nR -> nL``) from its left-pin net to
  the ``+24V`` (``3008``) rail nets (or a dual-DC ``+`` rail), with
  memoization and a cycle stack guard so parallel-branch backfeed loops can
  never recurse.
- Equations are ordered top-to-bottom, left-to-right by coil ``(y, x)``.

New blocks (``TOF``, ``CTU``, ``CTD``, ``NOT``, ``XOR``, ...) register in
``DRIVER_HANDLERS`` via :func:`register_driver` without touching traversal.
"""

from __future__ import annotations

from collections.abc import Callable

from open_cimu.model import CadComponent, CadNet, RungEquation

TRUE = "TRUE"

# Rail pin names that terminate a backtracked rung as the power source.
TRUE_RAILS = frozenset({"+24V", "+"})

COIL_KINDS = {"10060": "=", "10061": "S", "10062": "R"}


def _label(comp: CadComponent, prefix: str) -> str:
    return comp.label.strip() or f"{prefix}{comp.idx}"


def _combine(a: str | None, op: str, b: str | None) -> str | None:
    """Deterministic Boolean combination with TRUE absorption."""
    if a is None or b is None:
        return None
    if op == "AND":
        if a == TRUE:
            return b
        if b == TRUE:
            return a
    elif op == "OR" and (a == TRUE or b == TRUE):
        return TRUE
    return f"({a} {op} {b})"


class SolverState:
    """Per-coil solver state: pin->net maps, memo table, and cycle stack."""

    __slots__ = ("comp_by_idx", "memo", "nets", "pin_net", "stack", "trace")

    def __init__(
        self,
        nets: list[CadNet],
        components: list[CadComponent],
    ) -> None:
        self.nets = nets
        self.comp_by_idx = {c.idx: c for c in components}
        self.pin_net: dict[tuple[int, str], int] = {}
        for ni, net in enumerate(nets):
            for pin in net.pins:
                self.pin_net[(int(pin["idx"]), str(pin["pin"]))] = ni
        self.memo: dict[int, str | None] = {}
        self.stack: set[int] = set()
        self.trace: list[tuple[CadComponent, str]] | None = None

    def net_of(self, idx: int, pin: str) -> int | None:
        return self.pin_net.get((idx, pin))

    def solve_net(self, ni: int | None) -> str | None:
        """Backtrack one net Right-to-Left into a Boolean expression."""
        if ni is None:
            return None
        if ni in self.memo:
            return self.memo[ni]
        if ni in self.stack:
            return None  # cycle guard: parallel-branch backfeed loop
        net = self.nets[ni]
        if net.rail in TRUE_RAILS:
            self.memo[ni] = TRUE
            return TRUE

        self.stack.add(ni)
        parts: list[tuple[float, float, int, str]] = []
        for pin in net.pins:
            comp = self.comp_by_idx.get(int(pin["idx"]))
            if comp is None:
                continue
            entry = DRIVER_HANDLERS.get(comp.type_code)
            if entry is None or pin["pin"] not in entry.output_pins:
                continue
            sub = entry.handler(comp, self)
            if sub is not None:
                parts.append((comp.y, comp.x, comp.idx, sub))
                if self.trace is not None:
                    self.trace.append((comp, entry.role))
        self.stack.discard(ni)

        if not parts:
            # PLC input terminals are signal sources (operand tags)
            for pin in net.pins:
                if pin.get("family") == "plc" and str(pin["pin"]).startswith("I"):
                    self.memo[ni] = str(pin["pin"])
                    return str(pin["pin"])
            self.memo[ni] = None
            return None
        parts.sort(key=lambda t: (t[0], t[1], t[2]))  # deterministic order
        exprs = [p[3] for p in parts]
        result = exprs[0] if len(exprs) == 1 else "(" + " OR ".join(exprs) + ")"
        self.memo[ni] = result
        return result


DriverFn = Callable[[CadComponent, SolverState], "str | None"]


class _DriverEntry:
    __slots__ = ("handler", "output_pins", "role")

    def __init__(self, output_pins: tuple[str, ...], handler: DriverFn, role: str) -> None:
        self.output_pins = output_pins
        self.handler = handler
        self.role = role


DRIVER_HANDLERS: dict[str, _DriverEntry] = {}


def register_driver(
    type_code: str, output_pins: tuple[str, ...], role: str
) -> Callable[[DriverFn], DriverFn]:
    """Register a block handler so future blocks plug in without traversal changes."""

    def decorator(fn: DriverFn) -> DriverFn:
        DRIVER_HANDLERS[type_code] = _DriverEntry(output_pins, fn, role)
        return fn

    return decorator


# ---------------------------------------------------------------------------
# Registered block handlers (one small function per block type)
# ---------------------------------------------------------------------------

@register_driver("10050", ("R",), "contact")
def _contact_no(comp: CadComponent, state: SolverState) -> str | None:
    left = state.solve_net(state.net_of(comp.idx, "L"))
    return _combine(left, "AND", _label(comp, "K"))


@register_driver("10051", ("R",), "contact")
def _contact_nc(comp: CadComponent, state: SolverState) -> str | None:
    left = state.solve_net(state.net_of(comp.idx, "L"))
    return _combine(left, "AND", f"NOT {_label(comp, 'K')}")


@register_driver("8000", ("14",), "field_input")
def _field_no(comp: CadComponent, state: SolverState) -> str | None:
    upstream = state.solve_net(state.net_of(comp.idx, "13"))
    return _combine(upstream, "AND", _label(comp, "S"))


@register_driver("8004", ("14",), "field_input")
def _field_nc(comp: CadComponent, state: SolverState) -> str | None:
    upstream = state.solve_net(state.net_of(comp.idx, "13"))
    return _combine(upstream, "AND", f"NOT {_label(comp, 'S')}")


@register_driver("8008", ("14",), "field_input")
def _switch_no(comp: CadComponent, state: SolverState) -> str | None:
    upstream = state.solve_net(state.net_of(comp.idx, "13"))
    return _combine(upstream, "AND", _label(comp, "S"))


@register_driver("8012", ("14",), "field_input")
def _limit_switch(comp: CadComponent, state: SolverState) -> str | None:
    upstream = state.solve_net(state.net_of(comp.idx, "13"))
    return _combine(upstream, "AND", _label(comp, "A"))


@register_driver("10000", ("OUT",), "gate")
def _gate_and(comp: CadComponent, state: SolverState) -> str | None:
    a = state.solve_net(state.net_of(comp.idx, "IN1"))
    b = state.solve_net(state.net_of(comp.idx, "IN2"))
    return _combine(a, "AND", b)


@register_driver("10010", ("OUT",), "gate")
def _gate_or(comp: CadComponent, state: SolverState) -> str | None:
    a = state.solve_net(state.net_of(comp.idx, "IN1"))
    b = state.solve_net(state.net_of(comp.idx, "IN2"))
    return _combine(a, "OR", b)


@register_driver("10066", ("Q",), "timer")
def _ton(comp: CadComponent, state: SolverState) -> str | None:
    inn = state.solve_net(state.net_of(comp.idx, "IN"))
    if inn is None:
        return None
    pt = comp.params.get("preset", "").strip() or "?"
    return f"TON({_label(comp, 'T')}, IN={inn}, PT={pt})"


# ---------------------------------------------------------------------------
# Rung solving entry point
# ---------------------------------------------------------------------------

def _format_statement(label: str, kind: str, expr: str) -> str:
    if kind == "=":
        return f"{label} := {expr};"
    if kind == "S":
        return f"S({label}, {expr});"
    return f"R({label}, {expr});"


def _strip_outer_parens(expr: str) -> str:
    if len(expr) >= 2 and expr.startswith("(") and expr.endswith(")"):
        depth = 0
        for i, ch in enumerate(expr):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0 and i != len(expr) - 1:
                    return expr  # outer parens do not wrap the whole expr
        return expr[1:-1]
    return expr


def solve_rungs(
    components: list[CadComponent], nets: list[CadNet]
) -> list[RungEquation]:
    """Solve every Ladder/FBD coil into a deterministic Boolean/ST equation."""
    coils = [c for c in components if c.type_code in COIL_KINDS]
    coils.sort(key=lambda c: (c.y, c.x, c.idx))  # top-to-bottom, left-to-right
    equations: list[RungEquation] = []
    for coil in coils:
        # Fresh per-coil state so the element trace maps 1:1 to this rung.
        state = SolverState(nets, components)
        state.trace = []
        expr = state.solve_net(state.net_of(coil.idx, "L"))
        label = _label(coil, "Q")
        kind = COIL_KINDS[coil.type_code]
        if expr is None:
            equations.append(
                RungEquation(
                    coil_idx=coil.idx,
                    coil_label=label,
                    coil_kind=kind,
                    coil_type_code=coil.type_code,
                    st="",
                    expression="",
                    solved=False,
                    coil_x=coil.x,
                    coil_y=coil.y,
                    elements=[],
                )
            )
            continue
        expr = _strip_outer_parens(expr)
        elements = [
            {
                "idx": comp.idx,
                "type_code": comp.type_code,
                "label": comp.label,
                "role": role,
            }
            for comp, role in state.trace
        ]
        equations.append(
            RungEquation(
                coil_idx=coil.idx,
                coil_label=label,
                coil_kind=kind,
                coil_type_code=coil.type_code,
                st=_format_statement(label, kind, expr),
                expression=expr,
                solved=True,
                coil_x=coil.x,
                coil_y=coil.y,
                elements=elements,
            )
        )
    return equations


__all__ = [
    "COIL_KINDS",
    "DRIVER_HANDLERS",
    "TRUE",
    "TRUE_RAILS",
    "SolverState",
    "register_driver",
    "solve_rungs",
]
