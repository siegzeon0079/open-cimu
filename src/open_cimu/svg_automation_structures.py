"""Pure SVG GRAFCET, PLC, and terminal-marker glyphs."""

from __future__ import annotations

from open_cimu.svg_automation_common import _fn_box, _pin, _sym_rect, _text, _text_v


def _render_grafcet_initial_step(ctx, comp) -> None:
    """Initial step 10100: IEC 60848 double square with the step number."""
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    _sym_rect(ctx, bx0, by0, bx1, by1)
    _sym_rect(ctx, bx0 + 6, by0 + 6, bx1 - 6, by1 - 6)
    _text(
        ctx,
        (bx0 + bx1) / 2.0,
        (by0 + by1) / 2.0 + 4,
        comp.label,
        cls="var-lbl",
        size=12,
        weight=700,
    )


def _render_grafcet_step(ctx, comp) -> None:
    """Step 10101: IEC 60848 square with the step number."""
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    _sym_rect(ctx, bx0, by0, bx1, by1)
    _text(
        ctx,
        (bx0 + bx1) / 2.0,
        (by0 + by1) / 2.0 + 4,
        comp.label,
        cls="var-lbl",
        size=12,
        weight=700,
    )


def _render_grafcet_transition(ctx, comp) -> None:
    """Transition 10102: horizontal bar with the condition text beside it."""
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    mid_y = (by0 + by1) / 2.0
    ctx.add(f'<line x1="{bx0:.1f}" y1="{mid_y:.1f}" x2="{bx1:.1f}" y2="{mid_y:.1f}" class="sym"/>')
    condition = comp.tail_extra or comp.label
    _text(ctx, bx1 + 8, mid_y + 4, condition, cls="pin-lbl", size=9.5, anchor="start", weight=500)


def _render_grafcet_action(ctx, comp) -> None:
    """Action block 10103: rectangle carrying the action label."""
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    _sym_rect(ctx, bx0, by0, bx1, by1)
    _text(ctx, (bx0 + bx1) / 2.0, (by0 + by1) / 2.0 + 4, comp.label, cls="var-lbl", size=10.5)


def _render_grafcet_link_node(ctx, comp) -> None:
    """Link node 10106: degenerate point marker between chart elements."""
    px, py = ctx.px(comp.x, comp.y)
    ctx.add(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="1.8" class="pin-dot"/>')


def _render_grafcet_tag_marker(ctx, comp) -> None:
    """Step tag marker 10108: tiny square with its tag text."""
    px, py = ctx.px(comp.x, comp.y)
    ctx.add(f'<rect x="{px - 6:.1f}" y="{py - 6:.1f}" width="12" height="12" rx="0" class="sym"/>')
    _text(ctx, px, py + 4, comp.label, cls="pin-lbl", size=9.5, weight=500)


def _render_plc_terminal_strip(ctx, comp) -> None:
    """Terminal strip 10204 (inputs I0.x) / 10205 (outputs Q0.x).

    The channel tag renders rotated -90 degrees inside the strip so
    6-unit-spaced strips never collide horizontally.
    """
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    title = "DI" if comp.type_code == "10204" else "DQ"
    _fn_box(ctx, bx0, by0, bx1, by1, title, hdr_h=10.0)
    _text_v(ctx, (bx0 + bx1) / 2.0, (by0 + by1) / 2.0 + 14, comp.label, cls="var-lbl", size=10.5)


def _render_plc_module(ctx, comp) -> None:
    """Generic PLC module 10206: block with label + IP inside the body."""
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    mid_x, mid_y = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0
    _fn_box(ctx, bx0, by0, bx1, by1, "PLC", hdr_h=14.0)
    _text(ctx, mid_x, mid_y - 8, comp.label, cls="var-lbl", size=10.5)
    if comp.tail_extra:
        _text(ctx, mid_x, mid_y + 8, comp.tail_extra, cls="pin-lbl", size=9.5, weight=500)


def _render_terminal_marker(ctx, comp) -> None:
    """Compact terminal / connector markers verified on the local corpus.

    ``4012`` is a wire-end terminal label marker (anchor at the wire point,
    compact circle + label). ``4011`` is a vertical 2-pin terminal block /
    connector with pins at ``(0, 0)`` and ``(0, 12)``. ``4003``/``4004`` are
    the half-width and square connector markers; both draw their verified
    small body box with the terminal number.
    """
    code = comp.type_code
    px, py = ctx.px(comp.x, comp.y)
    if code == "4002":
        qx, qy = ctx.px(comp.x2, comp.y2)
        ctx.add(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{qx:.1f}" y2="{qy:.1f}" class="wire"/>')
        return
    if code == "4012":
        ctx.add(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2.4" class="sym" fill="none"/>')
        _text(ctx, px - 5, py + 3.5, comp.label, cls="pin-lbl", size=9.5, anchor="end", weight=500)
        return
    if code == "4011":
        y2 = ctx.px(comp.x, comp.y + 12.0)[1]
        ctx.add(
            f'<rect x="{px - 8:.1f}" y="{py:.1f}" width="16" height="{y2 - py:.1f}" '
            f'rx="0" class="sym" fill="none"/>'
        )
        _pin(ctx, px, py)
        _pin(ctx, px, y2)
        _text(ctx, px, (py + y2) / 2.0 + 3.5, comp.label, cls="pin-lbl", size=9.5, weight=500)
        return
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    _sym_rect(ctx, bx0, by0, bx1, by1)
    _text(
        ctx,
        (bx0 + bx1) / 2.0,
        (by0 + by1) / 2.0 + 3.5,
        comp.label,
        cls="pin-lbl",
        size=9.0,
        weight=500,
    )
