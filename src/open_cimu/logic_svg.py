"""IEC 61131-3 LAD / FBD SVG lowering (pure presentation module).

Imports only ``model`` and Python stdlib. Lowers solved :class:`RungEquation`
expressions into self-contained, XML-valid, theme-aware SVGs following the
shared sibling visualizer contract (LAD power rails, flush contact bars, curved
``<path>`` coil arcs, ISA-101 slate FB boxes, FBD inversion bubbles, zero
redundant 1-input gates, and a baked-in ``44px`` header strip).
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass

from open_cimu.model import RungEquation

MIN_LAD_WIDTH = 760
WIDE_SVG_THRESHOLD = 1600
HEADER_HEIGHT = 44

_TOKEN_RE = re.compile(r"\s*(\(|\)|,|=|[A-Za-z0-9_.\-:#/]+)")


# ---------------------------------------------------------------------------
# AST & safe recursive-descent parser (zero eval)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Var:
    """Identifier / operand reference."""

    name: str


@dataclass(frozen=True)
class Const:
    """Boolean literal (TRUE / FALSE)."""

    value: bool


@dataclass(frozen=True)
class Not:
    """Logical negation."""

    operand: Expr


@dataclass(frozen=True)
class And:
    """N-ary conjunction (series in LAD, '&' in FBD)."""

    items: tuple[Expr, ...]


@dataclass(frozen=True)
class Or:
    """N-ary disjunction (parallel in LAD, '>=1' in FBD)."""

    items: tuple[Expr, ...]


@dataclass(frozen=True)
class Ton:
    """On-delay timer function block call."""

    instance: str
    in_expr: Expr
    pt: str = ""


Expr = Var | Const | Not | And | Or | Ton


def _tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    pos = 0
    length = len(text)
    while pos < length:
        if text[pos].isspace():
            pos += 1
            continue
        match = _TOKEN_RE.match(text, pos)
        if not match:
            raise ValueError(f"Unexpected character at {pos}: {text[pos]!r}")
        tokens.append(match.group(1))
        pos = match.end()
    return tokens


class _Parser:
    def __init__(self, tokens: list[str]) -> None:
        self._tokens = tokens
        self._pos = 0

    def _peek(self) -> str | None:
        if self._pos < len(self._tokens):
            return self._tokens[self._pos]
        return None

    def _next(self) -> str:
        tok = self._tokens[self._pos]
        self._pos += 1
        return tok

    def _expect(self, expected: str) -> None:
        tok = self._peek()
        if tok != expected:
            raise ValueError(f"Expected {expected!r}, got {tok!r}")
        self._next()

    def parse(self) -> Expr:
        expr = self._parse_or()
        if self._peek() is not None:
            raise ValueError(f"Unexpected trailing token {self._peek()!r}")
        return expr

    def _parse_or(self) -> Expr:
        items = [self._parse_and()]
        while (tok := self._peek()) is not None and tok.upper() == "OR":
            self._next()
            items.append(self._parse_and())
        return items[0] if len(items) == 1 else Or(tuple(items))

    def _parse_and(self) -> Expr:
        items = [self._parse_not()]
        while (tok := self._peek()) is not None and tok.upper() == "AND":
            self._next()
            items.append(self._parse_not())
        return items[0] if len(items) == 1 else And(tuple(items))

    def _parse_not(self) -> Expr:
        tok = self._peek()
        if tok is not None and tok.upper() == "NOT":
            self._next()
            return Not(self._parse_not())
        return self._parse_primary()

    def _parse_primary(self) -> Expr:
        tok = self._peek()
        if tok is None:
            raise ValueError("Unexpected end of expression")
        if tok == "(":
            self._next()
            inner = self._parse_or()
            self._expect(")")
            return inner
        self._next()
        upper = tok.upper()
        if upper == "TON" and self._peek() == "(":
            return self._parse_ton()
        if upper == "TRUE":
            return Const(True)
        if upper == "FALSE":
            return Const(False)
        return Var(tok)

    def _parse_ton(self) -> Ton:
        self._expect("(")
        instance = "TON1"
        in_expr: Expr = Const(True)
        pt = ""
        arg_idx = 0
        while (tok := self._peek()) is not None and tok != ")":
            if tok == ",":
                self._next()
                continue
            if (
                tok.upper() == "IN"
                and self._pos + 1 < len(self._tokens)
                and self._tokens[self._pos + 1] == "="
            ):
                self._next()
                self._next()
                in_expr = self._parse_or()
            elif (
                tok.upper() == "PT"
                and self._pos + 1 < len(self._tokens)
                and self._tokens[self._pos + 1] == "="
            ):
                self._next()
                self._next()
                pt = self._next() if self._peek() not in (None, ",", ")") else ""
            elif arg_idx == 0:
                instance = self._next()
            elif arg_idx == 1:
                in_expr = self._parse_or()
            else:
                pt = self._next()
            arg_idx += 1
        self._expect(")")
        return Ton(instance=instance, in_expr=in_expr, pt=pt)


def parse_expression(expression: str) -> Expr:
    """Safely parse a Boolean/ST expression into an immutable AST.

    Falls back to a single ``Var`` node if the text is empty or unparseable.
    """
    text = (expression or "").strip()
    if not text:
        return Var("?")
    try:
        tokens = _tokenize(text)
        if not tokens:
            return Var("?")
        return _Parser(tokens).parse()
    except (ValueError, IndexError):
        return Var(text)


# ---------------------------------------------------------------------------
# Theme / SVG primitive helpers
# ---------------------------------------------------------------------------


def _palette(theme: str) -> dict[str, str]:
    if theme == "dark":
        return {
            "bg": "var(--svg-bg, #1C2026)",
            "hdr_bg": "var(--logic-hdr-bg, #252B33)",
            "hdr_line": "var(--logic-hdr-line, #38414D)",
            "ink": "var(--ink-primary, #E2E6EC)",
            "wire": "var(--svg-wire, #98A2B3)",
            "rail": "var(--svg-rail, #CBD5E1)",
            "box_fill": "var(--svg-box, #252B33)",
            "box_hdr": "var(--svg-box-hdr, #333C48)",
            "box_stroke": "var(--svg-box-stroke, #98A2B3)",
            "accent": "var(--svg-sym-accent, #60A5FA)",
            "pin": "var(--svg-pin-lbl, #98A2B3)",
        }
    return {
        "bg": "var(--svg-bg, #FFFFFF)",
        "hdr_bg": "var(--logic-hdr-bg, #E8EDF3)",
        "hdr_line": "var(--logic-hdr-line, #CBD5E1)",
        "ink": "var(--ink-primary, #1E242B)",
        "wire": "var(--svg-wire, #525D6B)",
        "rail": "var(--svg-rail, #1E242B)",
        "box_fill": "var(--svg-box, #FFFFFF)",
        "box_hdr": "var(--svg-box-hdr, #E2E8F0)",
        "box_stroke": "var(--svg-box-stroke, #525D6B)",
        "accent": "var(--svg-sym-accent, #2563EB)",
        "pin": "var(--svg-pin-lbl, #525D6B)",
    }


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _line(x1: float, y1: float, x2: float, y2: float, stroke: str, width: float = 1.5) -> str:
    return (
        f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
        f'stroke="{stroke}" stroke-width="{width:g}"/>'
    )


def _text(
    x: float,
    y: float,
    content: str,
    fill: str,
    size: int = 11,
    anchor: str = "middle",
    weight: str = "400",
    mono: bool = True,
) -> str:
    family = (
        'ui-monospace,&quot;Cascadia Code&quot;,Consolas,monospace'
        if mono
        else 'system-ui,-apple-system,&quot;Segoe UI&quot;,Arial,sans-serif'
    )
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" fill="{fill}" font-size="{size}" '
        f'font-weight="{weight}" text-anchor="{anchor}" '
        f'font-family="{family}">{_esc(content)}</text>'
    )


def _header_svg(width: float, rung_index: int, coil_label: str, mode: str, pal: dict[str, str]) -> list[str]:
    title = f"Rung {rung_index} \u2014 {coil_label or '?'}"
    pill_w = 46
    pill_h = 22
    pill_x = width - 16 - pill_w
    pill_y = (HEADER_HEIGHT - pill_h) / 2
    return [
        f'<rect x="0" y="0" width="{width:.1f}" height="{HEADER_HEIGHT}" fill="{pal["hdr_bg"]}"/>',
        _line(0, HEADER_HEIGHT, width, HEADER_HEIGHT, pal["hdr_line"], 1),
        _text(16, 27, title, pal["ink"], size=13, anchor="start", weight="700", mono=False),
        f'<rect x="{pill_x:.1f}" y="{pill_y:.1f}" width="{pill_w}" height="{pill_h}" rx="4" fill="#2563EB"/>',
        _text(
            pill_x + pill_w / 2,
            pill_y + 15,
            mode.upper(),
            "#FFFFFF",
            size=11,
            anchor="middle",
            weight="700",
            mono=False,
        ),
    ]


def _wrap_svg(width: float, height: float, cls: str, pal: dict[str, str], body: list[str]) -> str:
    w = round(width)
    h = round(height)
    classes = cls + (" wide-svg" if w > WIDE_SVG_THRESHOLD else "")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" class="{classes}" '
        f'width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="{pal["bg"]}"/>'
        + "".join(body)
        + "</svg>"
    )


# ---------------------------------------------------------------------------
# LAD Renderer
# ---------------------------------------------------------------------------


_LAD_CONTACT_W = 96
_LAD_CONTACT_H = 52
_LAD_BRANCH_GAP = 14
_LAD_TON_W = 104
_LAD_TON_HDR_H = 20
_LAD_TON_BODY_H = 44
_LAD_TON_H = _LAD_TON_HDR_H + _LAD_TON_BODY_H
_LAD_TON_LABEL_PAD = 18


def _lad_measure(expr: Expr) -> tuple[float, float, float]:
    """Return ``(width, height, port_offset_y)`` for a LAD AST subtree."""
    if isinstance(expr, (Var, Const)):
        return (_LAD_CONTACT_W, _LAD_CONTACT_H, 30.0)
    if isinstance(expr, Not):
        if isinstance(expr.operand, (Var, Const)):
            return (_LAD_CONTACT_W, _LAD_CONTACT_H, 30.0)
        w, h, py = _lad_measure(expr.operand)
        return (w + 24, h, py)
    if isinstance(expr, And):
        items = expr.items
        if not items:
            return (_LAD_CONTACT_W, _LAD_CONTACT_H, 30.0)
        if len(items) == 1:
            return _lad_measure(items[0])
        total_w = 0.0
        max_above = 0.0
        max_below = 0.0
        for item in items:
            iw, ih, ipy = _lad_measure(item)
            total_w += iw
            max_above = max(max_above, ipy)
            max_below = max(max_below, ih - ipy)
        return (total_w, max_above + max_below, max_above)
    if isinstance(expr, Or):
        items = expr.items
        if not items:
            return (_LAD_CONTACT_W, _LAD_CONTACT_H, 30.0)
        if len(items) == 1:
            return _lad_measure(items[0])
        max_w = 0.0
        total_h = 0.0
        first_py = 0.0
        for idx, item in enumerate(items):
            iw, ih, ipy = _lad_measure(item)
            max_w = max(max_w, iw)
            if idx == 0:
                first_py = ipy
            total_h += ih
        total_h += _LAD_BRANCH_GAP * (len(items) - 1)
        return (max_w + 32, total_h, first_py)
    if isinstance(expr, Ton):
        in_w, in_h, in_py = _lad_measure(expr.in_expr)
        box_pin_offset = _LAD_TON_LABEL_PAD + _LAD_TON_HDR_H + 15
        above = max(in_py, box_pin_offset)
        below = max(in_h - in_py, (_LAD_TON_LABEL_PAD + _LAD_TON_H) - box_pin_offset)
        return (in_w + 18 + _LAD_TON_W + 14, above + below, above)
    return (_LAD_CONTACT_W, _LAD_CONTACT_H, 30.0)


def _lad_draw(
    expr: Expr,
    x: float,
    y: float,
    width: float,
    port_y: float,
    pal: dict[str, str],
) -> list[str]:
    out: list[str] = []
    if isinstance(expr, (Var, Const)) or (isinstance(expr, Not) and isinstance(expr.operand, (Var, Const))):
        negated = isinstance(expr, Not)
        target = expr.operand if negated else expr
        if isinstance(target, Const):
            label = "TRUE" if target.value else "FALSE"
            if not target.value:
                negated = True
        else:
            label = target.name
        cx = x + width / 2
        gap = 6
        out.append(_line(x, port_y, cx - gap, port_y, pal["wire"]))
        out.append(_line(cx + gap, port_y, x + width, port_y, pal["wire"]))
        # Flush zero-gap contact bars (24px tall, 2px stroke)
        out.append(_line(cx - gap, port_y - 12, cx - gap, port_y + 12, pal["ink"], 2))
        out.append(_line(cx + gap, port_y - 12, cx + gap, port_y + 12, pal["ink"], 2))
        if negated:
            out.append(_line(cx - 5, port_y + 9, cx + 5, port_y - 9, pal["ink"], 1.5))
        out.append(_text(cx, port_y - 17, label, pal["ink"], size=11, weight="600"))
        return out

    if isinstance(expr, Not):
        # Compound negation fallback: wrap with labeled box and slash
        cx = x + width / 2
        out.extend(_lad_draw(expr.operand, x + 12, y, width - 24, port_y, pal))
        out.append(_line(x, port_y, x + 12, port_y, pal["wire"]))
        out.append(_line(x + width - 12, port_y, x + width, port_y, pal["wire"]))
        out.append(_text(cx, y + 10, "NOT", pal["pin"], size=9, weight="700"))
        return out

    if isinstance(expr, And):
        items = expr.items
        if len(items) == 1:
            return _lad_draw(items[0], x, y, width, port_y, pal)
        natural_w = sum(_lad_measure(it)[0] for it in items)
        cur_x = x
        extra = max(0.0, width - natural_w)
        if extra > 0:
            out.append(_line(cur_x, port_y, cur_x + extra / 2, port_y, pal["wire"]))
            cur_x += extra / 2
        for it in items:
            iw, _ih, ipy = _lad_measure(it)
            out.extend(_lad_draw(it, cur_x, port_y - ipy, iw, port_y, pal))
            cur_x += iw
        if cur_x < x + width:
            out.append(_line(cur_x, port_y, x + width, port_y, pal["wire"]))
        return out

    if isinstance(expr, Or):
        items = expr.items
        if len(items) == 1:
            return _lad_draw(items[0], x, y, width, port_y, pal)
        left_bus = x + 16
        right_bus = x + width - 16
        inner_w = max(40.0, right_bus - left_bus)
        branch_ys: list[float] = []
        cur_y = y
        for it in items:
            _iw, ih, ipy = _lad_measure(it)
            by = cur_y + ipy
            branch_ys.append(by)
            out.extend(_lad_draw(it, left_bus, cur_y, inner_w, by, pal))
            cur_y += ih + _LAD_BRANCH_GAP
        out.append(_line(x, port_y, left_bus, port_y, pal["wire"]))
        out.append(_line(right_bus, port_y, x + width, port_y, pal["wire"]))
        out.append(_line(left_bus, branch_ys[0], left_bus, branch_ys[-1], pal["wire"]))
        out.append(_line(right_bus, branch_ys[0], right_bus, branch_ys[-1], pal["wire"]))
        return out

    if isinstance(expr, Ton):
        in_w, _in_h, in_py = _lad_measure(expr.in_expr)
        box_x = x + in_w + 18
        box_top = port_y - (_LAD_TON_HDR_H + 15)
        # Incoming expression feeds IN pin aligned strictly with port_y
        out.extend(_lad_draw(expr.in_expr, x, port_y - in_py, in_w, port_y, pal))
        out.append(_line(x + in_w, port_y, box_x, port_y, pal["wire"]))
        # ISA-101 slate TON box
        out.append(
            _text(box_x + _LAD_TON_W / 2, box_top - 6, expr.instance, pal["ink"], size=11, weight="600")
        )
        out.append(
            f'<rect x="{box_x:.1f}" y="{box_top:.1f}" width="{_LAD_TON_W}" height="{_LAD_TON_H}" '
            f'fill="{pal["box_fill"]}" stroke="{pal["box_stroke"]}" stroke-width="1.5"/>'
        )
        out.append(
            f'<rect x="{box_x:.1f}" y="{box_top:.1f}" width="{_LAD_TON_W}" height="{_LAD_TON_HDR_H}" '
            f'fill="{pal["box_hdr"]}" stroke="{pal["box_stroke"]}" stroke-width="1.5"/>'
        )
        out.append(_text(box_x + _LAD_TON_W / 2, box_top + 14, "TON", pal["ink"], size=11, weight="700"))
        # Pin labels inside body (never on header divider)
        out.append(_text(box_x + 8, port_y + 4, "IN", pal["pin"], size=10, anchor="start"))
        out.append(_text(box_x + _LAD_TON_W - 8, port_y + 4, "Q", pal["pin"], size=10, anchor="end"))
        pt_y = box_top + _LAD_TON_HDR_H + 33
        out.append(_text(box_x + 8, pt_y + 4, "PT", pal["pin"], size=10, anchor="start"))
        if expr.pt:
            out.append(
                _text(box_x + _LAD_TON_W - 8, pt_y + 4, expr.pt, pal["ink"], size=10, anchor="end")
            )
        out.append(_line(box_x + _LAD_TON_W, port_y, x + width, port_y, pal["wire"]))
        return out

    return out


def render_rung_lad_svg(eq: RungEquation, rung_index: int, theme: str = "light") -> str:
    """Render one solved :class:`RungEquation` as an IEC 61131-3 LAD SVG."""
    pal = _palette(theme)
    ast = parse_expression(eq.expression)
    expr_w, expr_h, expr_py = _lad_measure(ast)

    rail_l = 28.0
    coil_zone_w = 104.0
    pad_x = 24.0
    pad_top = 24.0
    pad_bottom = 24.0

    content_w = expr_w + coil_zone_w + pad_x * 2
    width = max(float(MIN_LAD_WIDTH), rail_l + content_w + 28.0)
    rail_r = width - 28.0

    top_y = HEADER_HEIGHT + pad_top
    height = top_y + max(expr_h, 52.0) + pad_bottom
    port_y = top_y + max(expr_py, 30.0)

    body: list[str] = _header_svg(width, rung_index, eq.coil_label, "LAD", pal)
    # Power rails
    body.append(_line(rail_l, HEADER_HEIGHT + 12, rail_l, height - 12, pal["rail"], 2.5))
    body.append(_line(rail_r, HEADER_HEIGHT + 12, rail_r, height - 12, pal["rail"], 2.5))

    # Left rail -> expression -> coil -> right rail
    expr_x = rail_l + pad_x
    body.append(_line(rail_l, port_y, expr_x, port_y, pal["wire"]))
    body.extend(_lad_draw(ast, expr_x, port_y - expr_py, expr_w, port_y, pal))

    coil_cx = rail_r - 44.0
    coil_left_mid = coil_cx - 14.0
    coil_right_mid = coil_cx + 14.0
    body.append(_line(expr_x + expr_w, port_y, coil_left_mid, port_y, pal["wire"]))
    body.append(_line(coil_right_mid, port_y, rail_r, port_y, pal["wire"]))

    # Curved Bezier coil arcs (midpoint exact at cx - 14 / cx + 14 -> flush zero-gap)
    body.append(
        f'<path d="M {coil_cx - 10:.1f} {port_y - 12:.1f} '
        f'Q {coil_cx - 18:.1f} {port_y:.1f} {coil_cx - 10:.1f} {port_y + 12:.1f}" '
        f'fill="none" stroke="{pal["ink"]}" stroke-width="2"/>'
    )
    body.append(
        f'<path d="M {coil_cx + 10:.1f} {port_y - 12:.1f} '
        f'Q {coil_cx + 18:.1f} {port_y:.1f} {coil_cx + 10:.1f} {port_y + 12:.1f}" '
        f'fill="none" stroke="{pal["ink"]}" stroke-width="2"/>'
    )
    modifier = eq.coil_kind if eq.coil_kind in ("S", "R") else ""
    if modifier:
        body.append(_text(coil_cx, port_y + 4, modifier, pal["accent"], size=12, weight="700"))
    body.append(_text(coil_cx, port_y - 17, eq.coil_label or "?", pal["ink"], size=11, weight="700"))

    return _wrap_svg(width, height, "logic-svg lad-svg", pal, body)


# ---------------------------------------------------------------------------
# FBD Renderer
# ---------------------------------------------------------------------------


_FBD_VAR_W = 84
_FBD_VAR_H = 26
_FBD_GATE_W = 56
_FBD_GATE_HDR_H = 20
_FBD_PIN_STEP = 26
_FBD_CHILD_GAP = 10
_FBD_STAGE_GAP = 34
_FBD_TON_W = 96
_FBD_TON_HDR_H = 20
_FBD_TON_BODY_H = 44
_FBD_TON_H = _FBD_TON_HDR_H + _FBD_TON_BODY_H
_FBD_OUT_W = 48
_FBD_OUT_H = 36


def _fbd_unwrap_not(expr: Expr) -> tuple[Expr, bool]:
    """Strip outer ``Not`` layers so negation draws as an inversion bubble."""
    negated = False
    cur = expr
    while isinstance(cur, Not):
        negated = not negated
        cur = cur.operand
    return cur, negated


def _fbd_collapse_single(expr: Expr) -> Expr:
    """Eliminate redundant 1-input ``And`` / ``Or`` wrappers."""
    while isinstance(expr, (And, Or)) and len(expr.items) == 1:
        expr = expr.items[0]
    return expr


def _fbd_measure(expr: Expr) -> tuple[float, float, float]:
    """Return ``(width, height, out_offset_y)`` for an FBD AST subtree."""
    expr = _fbd_collapse_single(expr)
    if isinstance(expr, Not):
        return _fbd_measure(expr.operand)
    if isinstance(expr, (Var, Const)):
        return (_FBD_VAR_W, _FBD_VAR_H, _FBD_VAR_H / 2)
    if isinstance(expr, (And, Or)):
        items = expr.items
        if not items:
            return (_FBD_VAR_W, _FBD_VAR_H, _FBD_VAR_H / 2)
        max_cw = 0.0
        total_ch = 0.0
        for it in items:
            cw, ch, _cpy = _fbd_measure(it)
            max_cw = max(max_cw, cw)
            total_ch += ch
        total_ch += _FBD_CHILD_GAP * (len(items) - 1)
        gate_h = _FBD_GATE_HDR_H + max(30, len(items) * _FBD_PIN_STEP + 6)
        height = max(total_ch, gate_h)
        return (max_cw + _FBD_STAGE_GAP + _FBD_GATE_W, height, height / 2)
    if isinstance(expr, Ton):
        cw, ch, _cpy = _fbd_measure(expr.in_expr)
        height = max(ch, _FBD_TON_H + 18)
        return (cw + _FBD_STAGE_GAP + _FBD_TON_W, height, height / 2)
    return (_FBD_VAR_W, _FBD_VAR_H, _FBD_VAR_H / 2)


def _fbd_draw_edge(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    negated: bool,
    pal: dict[str, str],
) -> list[str]:
    """Route a wire from ``(x1, y1)`` to target pin ``(x2, y2)`` with optional bubble."""
    out: list[str] = []
    bubble_r = 4.0
    end_x = x2 - bubble_r * 2 if negated else x2
    if abs(y1 - y2) < 0.5:
        out.append(_line(x1, y1, end_x, y2, pal["wire"]))
    else:
        mid_x = (x1 + end_x) / 2
        out.append(_line(x1, y1, mid_x, y1, pal["wire"]))
        out.append(_line(mid_x, y1, mid_x, y2, pal["wire"]))
        out.append(_line(mid_x, y2, end_x, y2, pal["wire"]))
    if negated:
        out.append(
            f'<circle cx="{x2 - bubble_r:.1f}" cy="{y2:.1f}" r="{bubble_r:g}" '
            f'fill="{pal["box_fill"]}" stroke="{pal["wire"]}" stroke-width="1.5"/>'
        )
    return out


def _fbd_draw(
    expr: Expr,
    x: float,
    y: float,
    width: float,
    height: float,
    pal: dict[str, str],
) -> tuple[list[str], float, float]:
    """Draw FBD subtree; return ``(svg_elements, out_x, out_y)``."""
    expr = _fbd_collapse_single(expr)
    if isinstance(expr, Not):
        return _fbd_draw(expr.operand, x, y, width, height, pal)
    out: list[str] = []
    cy = y + height / 2
    if isinstance(expr, (Var, Const)):
        label = ("TRUE" if expr.value else "FALSE") if isinstance(expr, Const) else expr.name
        out.append(_text(x + _FBD_VAR_W - 6, cy + 4, label, pal["ink"], size=11, anchor="end", weight="600"))
        return (out, x + _FBD_VAR_W, cy)

    if isinstance(expr, (And, Or)):
        items = expr.items
        op_label = "&" if isinstance(expr, And) else ">=1"
        gate_x = x + width - _FBD_GATE_W
        gate_h = _FBD_GATE_HDR_H + max(30, len(items) * _FBD_PIN_STEP + 6)
        gate_y = cy - gate_h / 2
        # Shaded-header ISA-101 gate box
        out.append(
            f'<rect x="{gate_x:.1f}" y="{gate_y:.1f}" width="{_FBD_GATE_W}" height="{gate_h}" '
            f'fill="{pal["box_fill"]}" stroke="{pal["box_stroke"]}" stroke-width="1.5"/>'
        )
        out.append(
            f'<rect x="{gate_x:.1f}" y="{gate_y:.1f}" width="{_FBD_GATE_W}" height="{_FBD_GATE_HDR_H}" '
            f'fill="{pal["box_hdr"]}" stroke="{pal["box_stroke"]}" stroke-width="1.5"/>'
        )
        out.append(_text(gate_x + _FBD_GATE_W / 2, gate_y + 14, op_label, pal["ink"], size=12, weight="700"))

        child_h_total = sum(_fbd_measure(it)[1] for it in items) + _FBD_CHILD_GAP * (len(items) - 1)
        cur_y = cy - child_h_total / 2
        pin_area_top = gate_y + _FBD_GATE_HDR_H + 14
        pin_span = max(0.0, gate_h - _FBD_GATE_HDR_H - 28)
        for idx, raw_it in enumerate(items):
            it, negated = _fbd_unwrap_not(raw_it)
            cw, ch, _cpy = _fbd_measure(it)
            child_x = gate_x - _FBD_STAGE_GAP - cw
            c_elems, cx_out, cy_out = _fbd_draw(it, child_x, cur_y, cw, ch, pal)
            out.extend(c_elems)
            if len(items) == 1:
                pin_y = pin_area_top
            else:
                pin_y = pin_area_top + pin_span * idx / (len(items) - 1)
            out.extend(_fbd_draw_edge(cx_out, cy_out, gate_x, pin_y, negated, pal))
            cur_y += ch + _FBD_CHILD_GAP
        return (out, gate_x + _FBD_GATE_W, gate_y + gate_h / 2)

    if isinstance(expr, Ton):
        box_x = x + width - _FBD_TON_W
        box_y = cy - _FBD_TON_H / 2 + 6
        pin_y = box_y + _FBD_TON_HDR_H + 15
        in_expr, negated = _fbd_unwrap_not(expr.in_expr)
        cw, ch, _cpy = _fbd_measure(in_expr)
        child_x = box_x - _FBD_STAGE_GAP - cw
        c_elems, cx_out, cy_out = _fbd_draw(in_expr, child_x, cy - ch / 2, cw, ch, pal)
        out.extend(c_elems)
        out.extend(_fbd_draw_edge(cx_out, cy_out, box_x, pin_y, negated, pal))

        out.append(
            _text(box_x + _FBD_TON_W / 2, box_y - 6, expr.instance, pal["ink"], size=11, weight="600")
        )
        out.append(
            f'<rect x="{box_x:.1f}" y="{box_y:.1f}" width="{_FBD_TON_W}" height="{_FBD_TON_H}" '
            f'fill="{pal["box_fill"]}" stroke="{pal["box_stroke"]}" stroke-width="1.5"/>'
        )
        out.append(
            f'<rect x="{box_x:.1f}" y="{box_y:.1f}" width="{_FBD_TON_W}" height="{_FBD_TON_HDR_H}" '
            f'fill="{pal["box_hdr"]}" stroke="{pal["box_stroke"]}" stroke-width="1.5"/>'
        )
        out.append(_text(box_x + _FBD_TON_W / 2, box_y + 14, "TON", pal["ink"], size=11, weight="700"))
        out.append(_text(box_x + 8, pin_y + 4, "IN", pal["pin"], size=10, anchor="start"))
        out.append(_text(box_x + _FBD_TON_W - 8, pin_y + 4, "Q", pal["pin"], size=10, anchor="end"))
        pt_y = box_y + _FBD_TON_HDR_H + 33
        out.append(_text(box_x + 8, pt_y + 4, "PT", pal["pin"], size=10, anchor="start"))
        if expr.pt:
            out.append(_text(box_x + _FBD_TON_W - 8, pt_y + 4, expr.pt, pal["ink"], size=10, anchor="end"))
        return (out, box_x + _FBD_TON_W, pin_y)

    return (out, x + width, cy)


def render_rung_fbd_svg(eq: RungEquation, rung_index: int, theme: str = "light") -> str:
    """Render one solved :class:`RungEquation` as an IEC 61131-3 FBD SVG."""
    pal = _palette(theme)
    raw_ast = _fbd_collapse_single(parse_expression(eq.expression))
    ast, top_negated = _fbd_unwrap_not(raw_ast)
    expr_w, expr_h, _expr_py = _fbd_measure(ast)

    pad_x = 24.0
    pad_top = 28.0
    pad_bottom = 24.0

    content_w = expr_w + _FBD_STAGE_GAP + _FBD_OUT_W + pad_x * 2
    width = max(420.0, content_w)
    top_y = HEADER_HEIGHT + pad_top
    body_h = max(expr_h, _FBD_OUT_H + 20)
    height = top_y + body_h + pad_bottom

    body: list[str] = _header_svg(width, rung_index, eq.coil_label, "FBD", pal)

    out_x = width - pad_x - _FBD_OUT_W
    out_y = top_y + (body_h - _FBD_OUT_H) / 2
    out_mid_y = out_y + _FBD_OUT_H / 2

    expr_x = out_x - _FBD_STAGE_GAP - expr_w
    elems, cx_out, cy_out = _fbd_draw(ast, expr_x, top_y, expr_w, body_h, pal)
    body.extend(elems)
    body.extend(_fbd_draw_edge(cx_out, cy_out, out_x, out_mid_y, top_negated, pal))

    # Single-body output assignment box (=, S, R) with target tag centered above
    op = eq.coil_kind if eq.coil_kind in ("=", "S", "R") else "="
    body.append(_text(out_x + _FBD_OUT_W / 2, out_y - 7, eq.coil_label or "?", pal["ink"], size=11, weight="700"))
    body.append(
        f'<rect x="{out_x:.1f}" y="{out_y:.1f}" width="{_FBD_OUT_W}" height="{_FBD_OUT_H}" '
        f'fill="{pal["box_fill"]}" stroke="{pal["box_stroke"]}" stroke-width="1.5"/>'
    )
    body.append(
        _text(
            out_x + _FBD_OUT_W / 2,
            out_mid_y + 5,
            op,
            pal["accent"] if op in ("S", "R") else pal["ink"],
            size=14,
            weight="700",
        )
    )

    return _wrap_svg(width, height, "logic-svg fbd-svg", pal, body)


# ---------------------------------------------------------------------------
# Batch helper
# ---------------------------------------------------------------------------


def render_logic_svgs(
    equations: list[RungEquation],
    mode: str = "lad",
    theme: str = "light",
) -> list[str]:
    """Render SVGs for every solved equation in ``equations``."""
    renderer = render_rung_lad_svg if mode.lower() == "lad" else render_rung_fbd_svg
    return [
        renderer(eq, idx, theme=theme)
        for idx, eq in enumerate(equations, start=1)
        if eq.solved
    ]


__all__ = [
    "HEADER_HEIGHT",
    "MIN_LAD_WIDTH",
    "And",
    "Const",
    "Expr",
    "Not",
    "Or",
    "Ton",
    "Var",
    "parse_expression",
    "render_logic_svgs",
    "render_rung_fbd_svg",
    "render_rung_lad_svg",
]
