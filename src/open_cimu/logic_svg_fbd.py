"""Function Block Diagram layout and SVG emission."""

from __future__ import annotations

from open_cimu.logic_svg_common import HEADER_HEIGHT, _header_svg, _line, _palette, _text, _wrap_svg
from open_cimu.logic_svg_expr import And, Const, Expr, Not, Or, Ton, Var, parse_expression
from open_cimu.model import RungEquation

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
        out.append(
            _text(
                x + _FBD_VAR_W - 6, cy + 4, label, pal["ink"], size=11, anchor="end", weight="600"
            )
        )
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
        out.append(
            _text(
                gate_x + _FBD_GATE_W / 2, gate_y + 14, op_label, pal["ink"], size=12, weight="700"
            )
        )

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
            _text(
                box_x + _FBD_TON_W / 2, box_y - 6, expr.instance, pal["ink"], size=11, weight="600"
            )
        )
        out.append(
            f'<rect x="{box_x:.1f}" y="{box_y:.1f}" width="{_FBD_TON_W}" height="{_FBD_TON_H}" '
            f'fill="{pal["box_fill"]}" stroke="{pal["box_stroke"]}" stroke-width="1.5"/>'
        )
        out.append(
            f'<rect x="{box_x:.1f}" y="{box_y:.1f}" width="{_FBD_TON_W}" height="{_FBD_TON_HDR_H}" '
            f'fill="{pal["box_hdr"]}" stroke="{pal["box_stroke"]}" stroke-width="1.5"/>'
        )
        out.append(
            _text(box_x + _FBD_TON_W / 2, box_y + 14, "TON", pal["ink"], size=11, weight="700")
        )
        out.append(_text(box_x + 8, pin_y + 4, "IN", pal["pin"], size=10, anchor="start"))
        out.append(_text(box_x + _FBD_TON_W - 8, pin_y + 4, "Q", pal["pin"], size=10, anchor="end"))
        pt_y = box_y + _FBD_TON_HDR_H + 33
        out.append(_text(box_x + 8, pt_y + 4, "PT", pal["pin"], size=10, anchor="start"))
        if expr.pt:
            out.append(
                _text(box_x + _FBD_TON_W - 8, pt_y + 4, expr.pt, pal["ink"], size=10, anchor="end")
            )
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
    body.append(
        _text(
            out_x + _FBD_OUT_W / 2,
            out_y - 7,
            eq.coil_label or "?",
            pal["ink"],
            size=11,
            weight="700",
        )
    )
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
