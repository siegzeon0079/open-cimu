"""Pneumatic sequence-of-motion extractor from solved PLC equations.

Pure module: consumes a ``ProjectDossier`` (components, ``equations``,
``plc_io``) and produces a ``PneumaticSequence`` with step-by-step
``A+``/``A-`` motion notation. Zero ``eval()`` — uses a small recursive-descent
Boolean expression parser.
"""

from __future__ import annotations

from dataclasses import dataclass

from .model import CadComponent, PneumaticSequence, PneumaticStep, ProjectDossier, RungEquation

CYLINDER_CODES = frozenset({"10500", "10501"})
MAX_MICRO_SCANS = 16
MAX_MACRO_STEPS = 16


# ---------------------------------------------------------------------------
# Safe recursive-descent Boolean evaluator (zero eval())
# ---------------------------------------------------------------------------


@dataclass
class _Tok:
    kind: str  # IDENT, AND, OR, NOT, LPAREN, RPAREN, COMMA, EQ, EOF
    val: str


def _tokenize(expr: str) -> list[_Tok]:
    tokens: list[_Tok] = []
    i = 0
    n = len(expr)
    while i < n:
        ch = expr[i]
        if ch.isspace():
            i += 1
            continue
        if ch == "(":
            tokens.append(_Tok("LPAREN", "("))
            i += 1
        elif ch == ")":
            tokens.append(_Tok("RPAREN", ")"))
            i += 1
        elif ch == ",":
            tokens.append(_Tok("COMMA", ","))
            i += 1
        elif ch == "=":
            tokens.append(_Tok("EQ", "="))
            i += 1
        elif ch.isalnum() or ch in ("_", ".", "-", ":"):
            j = i
            while j < n and (expr[j].isalnum() or expr[j] in ("_", ".", "-", ":")):
                j += 1
            word = expr[i:j]
            upper = word.upper()
            if upper in ("AND", "OR", "NOT"):
                tokens.append(_Tok(upper, upper))
            else:
                tokens.append(_Tok("IDENT", word))
            i = j
        else:
            i += 1
    tokens.append(_Tok("EOF", ""))
    return tokens


class _BoolParser:
    def __init__(self, tokens: list[_Tok], env: dict[str, bool]) -> None:
        self.tokens = tokens
        self.pos = 0
        self.env = env

    def _peek(self) -> _Tok:
        return self.tokens[self.pos]

    def _eat(self, kind: str | None = None) -> _Tok:
        tok = self._peek()
        if kind is not None and tok.kind != kind:
            raise ValueError(f"Expected {kind}, got {tok.kind}")
        self.pos += 1
        return tok

    def parse(self) -> bool:
        if self._peek().kind == "EOF":
            return False
        val = self._parse_or()
        return val

    def _parse_or(self) -> bool:
        val = self._parse_and()
        while self._peek().kind == "OR":
            self._eat("OR")
            rhs = self._parse_and()
            val = val or rhs
        return val

    def _parse_and(self) -> bool:
        val = self._parse_not()
        while self._peek().kind == "AND":
            self._eat("AND")
            rhs = self._parse_not()
            val = val and rhs
        return val

    def _parse_not(self) -> bool:
        if self._peek().kind == "NOT":
            self._eat("NOT")
            return not self._parse_not()
        return self._parse_atom()

    def _parse_atom(self) -> bool:
        tok = self._peek()
        if tok.kind == "LPAREN":
            self._eat("LPAREN")
            val = self._parse_or()
            if self._peek().kind == "RPAREN":
                self._eat("RPAREN")
            return val
        if tok.kind == "IDENT":
            self._eat("IDENT")
            upper = tok.val.upper()
            if upper == "TRUE":
                return True
            if upper == "FALSE":
                return False
            if upper == "TON" and self._peek().kind == "LPAREN":
                return self._parse_ton()
            return bool(self.env.get(tok.val, False) or self.env.get(upper, False))
        return False

    def _parse_ton(self) -> bool:
        """Parse ``TON(<lbl>, IN=<expr>, PT=<preset>)`` and pass ``IN`` through."""
        self._eat("LPAREN")
        depth = 1
        in_val = False
        while depth > 0 and self._peek().kind != "EOF":
            tok = self._peek()
            if tok.kind == "LPAREN":
                depth += 1
                self._eat()
            elif tok.kind == "RPAREN":
                depth -= 1
                self._eat()
            elif depth == 1 and tok.kind == "IDENT" and tok.val.upper() == "IN":
                self._eat("IDENT")
                if self._peek().kind == "EQ":
                    self._eat("EQ")
                    in_val = self._parse_or()
            else:
                self._eat()
        return in_val


def eval_bool_expr(expr: str, env: dict[str, bool]) -> bool:
    """Safely evaluate a solved Boolean rung expression against ``env``."""
    if not expr or not expr.strip():
        return False
    try:
        tokens = _tokenize(expr)
        return _BoolParser(tokens, env).parse()
    except ValueError:
        return False


# ---------------------------------------------------------------------------
# Cylinder & I/O mapping helpers
# ---------------------------------------------------------------------------


def _norm(s: str) -> str:
    return s.strip().lower()


def _build_io_maps(dossier: ProjectDossier) -> tuple[dict[str, str], dict[str, str], list[tuple[str, str]]]:
    """Return (tag_to_input_addr, tag_to_output_addr, mapped_inputs)."""
    tag_to_in: dict[str, str] = {}
    tag_to_out: dict[str, str] = {}
    mapped_inputs: list[tuple[str, str]] = []
    for ch in dossier.plc_io:
        if not ch.mapped or not ch.terminal:
            continue
        if ch.direction == "input":
            if ch.field_device:
                tag_to_in[_norm(ch.field_device)] = ch.terminal
            mapped_inputs.append((ch.terminal, ch.field_device))
        elif ch.direction == "output" and ch.field_device:
            tag_to_out[_norm(ch.field_device)] = ch.terminal
    return tag_to_in, tag_to_out, mapped_inputs


def _collect_cylinders(
    components: list[CadComponent],
    tag_to_in: dict[str, str],
    tag_to_out: dict[str, str],
) -> list[dict[str, object]]:
    cyls: list[dict[str, object]] = []
    for comp in components:
        if comp.type_code not in CYLINDER_CODES:
            continue
        p = comp.params
        raw_tag = p.get("tag", "") or comp.label or f"C{len(cyls) + 1}"
        tag = raw_tag.lstrip("-") or raw_tag
        valve_type = p.get("valve_type", "unknown")
        ext_sol = p.get("extend_solenoid", "")
        ret_sol = p.get("retract_solenoid", "")
        ret_lim = p.get("retracted_limit", "")
        ext_lim = p.get("extended_limit", "")

        has_active_retract = (
            valve_type == "bistable_5_2"
            or (valve_type == "unknown" and bool(ret_sol) and ret_sol != "-A-")
        )
        cyls.append({
            "tag": tag,
            "valve_type": valve_type,
            "extend_q": tag_to_out.get(_norm(ext_sol), ""),
            "retract_q": tag_to_out.get(_norm(ret_sol), "") if has_active_retract else "",
            "retracted_i": tag_to_in.get(_norm(ret_lim), ""),
            "extended_i": tag_to_in.get(_norm(ext_lim), ""),
        })
    return cyls


# ---------------------------------------------------------------------------
# Synchronous-scan simulator
# ---------------------------------------------------------------------------


def _step_equations(
    equations: list[RungEquation],
    env: dict[str, bool],
) -> dict[str, bool]:
    """Evaluate all solved equations once against ``env``."""
    nxt = dict(env)
    for eq in equations:
        if not eq.solved or not eq.coil_label:
            continue
        val = eval_bool_expr(eq.expression, env)
        if eq.coil_kind in ("S", "set"):
            if val:
                nxt[eq.coil_label] = True
        elif eq.coil_kind in ("R", "reset"):
            if val:
                nxt[eq.coil_label] = False
        else:
            nxt[eq.coil_label] = val
    return nxt


def _apply_limit_switches(
    env: dict[str, bool],
    cyls: list[dict[str, object]],
    positions: list[int],
) -> dict[str, bool]:
    out = dict(env)
    for cyl, pos in zip(cyls, positions):
        ret_i = str(cyl["retracted_i"])
        ext_i = str(cyl["extended_i"])
        if ret_i:
            out[ret_i] = pos == 0
        if ext_i:
            out[ext_i] = pos == 1
    return out


def _format_step_notation(actions: list[str]) -> str:
    if not actions:
        return ""
    if len(actions) == 1:
        return actions[0]
    return "(" + "".join(actions) + ")"


def _simulate_candidate(
    cyls: list[dict[str, object]],
    equations: list[RungEquation],
    start_addr: str,
) -> tuple[list[PneumaticStep], bool]:
    """Pulse ``start_addr`` for 1 scan and step until fixed point or cycle."""
    positions = [0] * len(cyls)
    env: dict[str, bool] = {}
    env = _apply_limit_switches(env, cyls, positions)
    if start_addr:
        env[start_addr] = True

    steps: list[PneumaticStep] = []
    seen_states: set[tuple[tuple[int, ...], tuple[tuple[str, bool], ...]]] = set()
    cyclic = False

    output_addrs = {
        str(c[k])
        for c in cyls
        for k in ("extend_q", "retract_q")
        if c[k]
    }
    relay_coils = {
        eq.coil_label
        for eq in equations
        if eq.solved and eq.coil_label and eq.coil_label not in output_addrs
    }
    limit_addrs = sorted({
        str(c[k])
        for c in cyls
        for k in ("retracted_i", "extended_i")
        if c[k]
    })

    for step_idx in range(1, MAX_MACRO_STEPS + 1):
        # Micro-scan until PLC coils reach fixed point
        for _ in range(MAX_MICRO_SCANS):
            nxt = _step_equations(equations, env)
            if nxt == env:
                break
            env = nxt

        # Clear 1-scan start pulse after first scan settles
        if step_idx == 1 and start_addr:
            env[start_addr] = False
            for _ in range(MAX_MICRO_SCANS):
                nxt = _step_equations(equations, env)
                if nxt == env:
                    break
                env = nxt

        # Evaluate cylinder physics
        new_positions = list(positions)
        actions: list[str] = []
        for idx, cyl in enumerate(cyls):
            ext_q = bool(env.get(str(cyl["extend_q"]), False)) if cyl["extend_q"] else False
            ret_q = bool(env.get(str(cyl["retract_q"]), False)) if cyl["retract_q"] else False
            vtype = str(cyl["valve_type"])
            tag = str(cyl["tag"])
            pos = positions[idx]

            if vtype == "bistable_5_2" or (vtype == "unknown" and cyl["retract_q"]):
                if ext_q and not ret_q and pos == 0:
                    new_positions[idx] = 1
                    actions.append(f"{tag}+")
                elif ret_q and not ext_q and pos == 1:
                    new_positions[idx] = 0
                    actions.append(f"{tag}-")
            else:
                if ext_q and pos == 0:
                    new_positions[idx] = 1
                    actions.append(f"{tag}+")
                elif not ext_q and pos == 1:
                    new_positions[idx] = 0
                    actions.append(f"{tag}-")

        if not actions:
            break

        active_outputs = sorted(q for q in output_addrs if env.get(q, False))
        active_relays = sorted(r for r in relay_coils if env.get(r, False))
        positions = new_positions
        env = _apply_limit_switches(env, cyls, positions)
        limit_states = {addr: bool(env.get(addr, False)) for addr in limit_addrs}

        steps.append(
            PneumaticStep(
                step_index=len(steps) + 1,
                actions=actions,
                notation=_format_step_notation(actions),
                active_outputs=active_outputs,
                active_relays=active_relays,
                limit_states=limit_states,
            )
        )

        state_key = (
            tuple(positions),
            tuple(sorted((k, v) for k, v in env.items() if k in relay_coils or k in output_addrs)),
        )
        if state_key in seen_states:
            cyclic = True
            break
        seen_states.add(state_key)

    return steps, cyclic


def extract_pneumatic_sequence(dossier: ProjectDossier) -> PneumaticSequence:
    """Extract the pneumatic sequence-of-motion from ``dossier``."""
    tag_to_in, tag_to_out, mapped_inputs = _build_io_maps(dossier)
    cyls = _collect_cylinders(dossier.components, tag_to_in, tag_to_out)
    if not cyls:
        return PneumaticSequence()

    limit_addrs = {
        str(c[k])
        for c in cyls
        for k in ("retracted_i", "extended_i")
        if c[k]
    }
    candidates = [
        (addr, tag)
        for addr, tag in mapped_inputs
        if addr not in limit_addrs
    ]
    if not candidates:
        candidates = [("", "")]

    best_steps: list[PneumaticStep] = []
    best_cyclic = False
    best_trigger = ""

    for addr, tag in candidates:
        steps, cyclic = _simulate_candidate(cyls, dossier.equations, addr)
        if len(steps) > len(best_steps):
            best_steps = steps
            best_cyclic = cyclic
            best_trigger = f"{addr} ({tag})" if addr and tag else addr

    notation = " -> ".join(s.notation for s in best_steps) if best_steps else ""
    return PneumaticSequence(
        notation=notation,
        trigger_input=best_trigger,
        cyclic=best_cyclic,
        cylinders=cyls,
        steps=best_steps,
    )


__all__ = ["eval_bool_expr", "extract_pneumatic_sequence"]
