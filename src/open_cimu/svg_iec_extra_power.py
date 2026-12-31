"""Pure SVG breaker and transformer/power-supply glyphs."""

from __future__ import annotations

from open_cimu.svg_iec_extra_common import (
    _BREAKER_POLES,
    _THERMAL_BREAKERS,
    _pin,
    _pin_names,
    _span_y_bot,
    _text,
)


def render_breaker(ctx, comp) -> None:
    """IEC 60617 circuit breakers: 1/2/3/4 vertical poles at dx = 0, 6, ...

    Each pole is a diagonal blade hinged at the bottom stub, leaning up-left
    onto the top stationary contact which carries the small IEC trip cross
    (``x``). The poles share a dashed mechanical link; the thermal-magnetic
    variants (6008/6009/6010) add a small trip box on that link.
    """
    code = comp.type_code
    poles = _BREAKER_POLES[code]
    thermal = code in _THERMAL_BREAKERS
    py = ctx.px(comp.x, comp.y)[1]
    names = _pin_names(comp)
    y_bot = _span_y_bot(ctx, comp)
    mid = (py + y_bot) / 2.0
    xs = [ctx.px(comp.x + 6.0 * k, comp.y)[0] for k in range(poles)]
    for k, sx in enumerate(xs):
        # top stub down to the stationary contact, trip cross on top of it
        ctx.add(f'<line x1="{sx:.1f}" y1="{py:.1f}" x2="{sx:.1f}" y2="{mid - 8:.1f}" class="sym"/>')
        ctx.add(
            f'<line x1="{sx - 3:.1f}" y1="{mid - 11:.1f}" x2="{sx + 3:.1f}" '
            f'y2="{mid - 5:.1f}" class="sym"/>'
        )
        ctx.add(
            f'<line x1="{sx - 3:.1f}" y1="{mid - 5:.1f}" x2="{sx + 3:.1f}" '
            f'y2="{mid - 11:.1f}" class="sym"/>'
        )
        # diagonal blade hinged at the bottom stub, leaning onto the contact
        ctx.add(
            f'<line x1="{sx:.1f}" y1="{mid + 8:.1f}" x2="{sx - 6:.1f}" '
            f'y2="{mid - 6:.1f}" class="sym"/>'
        )
        ctx.add(
            f'<line x1="{sx:.1f}" y1="{mid + 8:.1f}" x2="{sx:.1f}" y2="{y_bot:.1f}" class="sym"/>'
        )
        _pin(ctx, sx, py)
        _pin(ctx, sx, y_bot)
        if len(names) > 1 + k and names[1 + k]:
            _text(
                ctx, sx - 4, py + 3, names[1 + k], cls="pin-lbl", size=9.5, anchor="end", weight=500
            )
        if len(names) > 1 + poles + k and names[1 + poles + k]:
            _text(
                ctx,
                sx - 4,
                y_bot - 4,
                names[1 + poles + k],
                cls="pin-lbl",
                size=9.5,
                anchor="end",
                weight=500,
            )
    # dashed mechanical link across all poles (through the trip box on thermal)
    link_x1 = xs[-1] + (14.0 if thermal else 0.0)
    ctx.add(
        f'<line x1="{xs[0]:.1f}" y1="{mid:.1f}" x2="{link_x1:.1f}" y2="{mid:.1f}" class="act"/>'
    )
    if thermal:
        ctx.add(
            f'<rect x="{xs[-1] + 5:.1f}" y="{mid - 3:.1f}" width="9" height="6" '
            f'rx="0" class="sym" fill="none"/>'
        )
    _text(ctx, link_x1 + 8, mid + 4, comp.label, anchor="start")


def render_transformer_psu(ctx, comp) -> None:
    """IEC transformer (3012) and DC power supplies (3013/3014).

    ``3012`` draws two winding rectangles over a two-line core with
    primary pins on top and secondary pins on the bottom row; ``3013`` /
    ``3014`` draw the PSU rectangle with L/N primary pins, +/- outputs,
    and the extra PE pin on ``3014``.
    """
    code = comp.type_code
    px, py = ctx.px(comp.x, comp.y)
    names = _pin_names(comp)
    y_bot = _span_y_bot(ctx, comp)
    mid = (py + y_bot) / 2.0
    tx2 = ctx.px(comp.x + 6.0, comp.y)[0]
    body_x0 = px - 6.0
    body_x1 = tx2 + 6.0
    if code == "3012":
        # primary winding (top) and secondary winding (bottom) over the core
        ctx.add(
            f'<rect x="{body_x0:.1f}" y="{py + 10:.1f}" width="{body_x1 - body_x0:.1f}" '
            f'height="{mid - py - 16:.1f}" rx="0" class="sym" fill="none"/>'
        )
        ctx.add(
            f'<rect x="{body_x0:.1f}" y="{mid + 6:.1f}" width="{body_x1 - body_x0:.1f}" '
            f'height="{mid - py - 16:.1f}" rx="0" class="sym" fill="none"/>'
        )
        for core_y in (mid - 2.0, mid + 2.0):
            ctx.add(
                f'<line x1="{body_x0:.1f}" y1="{core_y:.1f}" '
                f'x2="{body_x1:.1f}" y2="{core_y:.1f}" class="sym"/>'
            )
    else:
        ctx.add(
            f'<rect x="{body_x0:.1f}" y="{py + 10:.1f}" width="{body_x1 - body_x0:.1f}" '
            f'height="{y_bot - py - 20:.1f}" rx="0" class="sym" fill="none"/>'
        )
        _text(ctx, px, py + 24, "L", cls="pin-lbl", size=9.5, weight=700)
        _text(ctx, tx2, py + 24, "N", cls="pin-lbl", size=9.5, weight=700)
        _text(ctx, px, y_bot - 16, "+", cls="pin-lbl", size=9.5, weight=700)
        _text(ctx, tx2, y_bot - 16, "-", cls="pin-lbl", size=9.5, weight=700)
        if code == "3014":
            tx3 = ctx.px(comp.x + 12.0, comp.y)[0]
            ctx.add(
                f'<line x1="{tx3:.1f}" y1="{y_bot - 10:.1f}" x2="{tx3:.1f}" y2="{y_bot:.1f}" class="sym"/>'
            )
            _text(ctx, tx3, y_bot - 16, "PE", cls="pin-lbl", size=9.5, weight=700)
            _pin(ctx, tx3, y_bot)
    # primary leads into the body top, secondary leads out of the body bottom
    for tx in (px, tx2):
        ctx.add(f'<line x1="{tx:.1f}" y1="{py:.1f}" x2="{tx:.1f}" y2="{py + 10:.1f}" class="sym"/>')
        ctx.add(
            f'<line x1="{tx:.1f}" y1="{y_bot - 10:.1f}" x2="{tx:.1f}" y2="{y_bot:.1f}" class="sym"/>'
        )
        _pin(ctx, tx, py)
        _pin(ctx, tx, y_bot)
    if len(names) > 1 and names[1]:
        _text(ctx, px - 10, py + 3, names[1], cls="pin-lbl", size=9.5, anchor="end", weight=500)
    if len(names) > 2 and names[2]:
        _text(ctx, tx2 + 10, py + 3, names[2], cls="pin-lbl", size=9.5, anchor="start", weight=500)
    if len(names) > 3 and names[3]:
        _text(ctx, px - 10, y_bot - 4, names[3], cls="pin-lbl", size=9.5, anchor="end", weight=500)
    if len(names) > 4 and names[4]:
        _text(
            ctx, tx2 + 10, y_bot - 4, names[4], cls="pin-lbl", size=9.5, anchor="start", weight=500
        )
    _text(ctx, body_x1 + 10, mid + 4, comp.label, anchor="start")
