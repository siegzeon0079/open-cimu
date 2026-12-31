"""Ladder layout and SVG emission."""

from __future__ import annotations

from open_cimu.logic_svg_common import (
    HEADER_HEIGHT,
    MIN_LAD_WIDTH,
    _header_svg,
    _line,
    _palette,
    _text,
    _wrap_svg,
)
from open_cimu.logic_svg_expr import And, Const, Expr, Not, Or, Ton, Var, parse_expression
from open_cimu.model import RungEquation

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
    if isinstance(expr, (Var, Const)) or (
        isinstance(expr, Not) and isinstance(expr.operand, (Var, Const))
    ):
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
            _text(
                box_x + _LAD_TON_W / 2,
                box_top - 6,
                expr.instance,
                pal["ink"],
                size=11,
                weight="600",
            )
        )
        out.append(
            f'<rect x="{box_x:.1f}" y="{box_top:.1f}" width="{_LAD_TON_W}" height="{_LAD_TON_H}" '
            f'fill="{pal["box_fill"]}" stroke="{pal["box_stroke"]}" stroke-width="1.5"/>'
        )
        out.append(
            f'<rect x="{box_x:.1f}" y="{box_top:.1f}" width="{_LAD_TON_W}" height="{_LAD_TON_HDR_H}" '
            f'fill="{pal["box_hdr"]}" stroke="{pal["box_stroke"]}" stroke-width="1.5"/>'
        )
        out.append(
            _text(box_x + _LAD_TON_W / 2, box_top + 14, "TON", pal["ink"], size=11, weight="700")
        )
        # Pin labels inside body (never on header divider)
        out.append(_text(box_x + 8, port_y + 4, "IN", pal["pin"], size=10, anchor="start"))
        out.append(
            _text(box_x + _LAD_TON_W - 8, port_y + 4, "Q", pal["pin"], size=10, anchor="end")
        )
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
    body.append(
        _text(coil_cx, port_y - 17, eq.coil_label or "?", pal["ink"], size=11, weight="700")
    )

    return _wrap_svg(width, height, "logic-svg lad-svg", pal, body)
