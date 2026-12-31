"""Pure SVG changeover, panel, sensor, and control glyphs."""

from __future__ import annotations

from open_cimu.svg_iec_extra_common import (
    _SENSOR_3WIRE,
    _contact_v,
    _pin,
    _pin_names,
    _span_y_bot,
    _text,
)


def render_changeover(ctx, comp) -> None:
    """Dual NO+NC changeover contacts: NC column at dx = 0, NO at dx = 6.

    ``8011`` carries the selector-arrow actuator, ``8014`` the roller, and
    ``8018`` the thermal trip step — all ganged to both blades by one
    dashed mechanical link.
    """
    code = comp.type_code
    px, py = ctx.px(comp.x, comp.y)
    names = _pin_names(comp)
    y_bot = _span_y_bot(ctx, comp)
    mid = (py + y_bot) / 2.0
    sx1 = ctx.px(comp.x + 6.0, comp.y)[0]
    _contact_v(ctx, px, py, y_bot, nc=True)
    _contact_v(ctx, sx1, py, y_bot, nc=False)
    for sx in (px, sx1):
        _pin(ctx, sx, py)
        _pin(ctx, sx, y_bot)
    # dashed mechanical link ganging both blades to the shared actuator
    ctx.add(
        f'<line x1="{px - 4:.1f}" y1="{mid:.1f}" x2="{sx1 + 4:.1f}" y2="{mid:.1f}" class="act"/>'
    )
    if code == "8011":  # selector switch: solid stem with an arrowhead
        ctx.add(
            f'<line x1="{px - 4:.1f}" y1="{mid:.1f}" x2="{px - 14:.1f}" y2="{mid - 6:.1f}" class="sym"/>'
        )
        ctx.add(
            f'<line x1="{px - 14:.1f}" y1="{mid - 6:.1f}" x2="{px - 10:.1f}" y2="{mid - 6:.1f}" class="sym"/>'
        )
        ctx.add(
            f'<line x1="{px - 14:.1f}" y1="{mid - 6:.1f}" x2="{px - 14:.1f}" y2="{mid - 2:.1f}" class="sym"/>'
        )
    elif code == "8014":  # roller limit switch
        ctx.add(
            f'<line x1="{px - 11:.1f}" y1="{mid:.1f}" x2="{px - 4:.1f}" y2="{mid:.1f}" class="act"/>'
        )
        ctx.add(f'<circle cx="{px - 15:.1f}" cy="{mid:.1f}" r="3.5" class="sym" fill="none"/>')
    else:  # 8018: thermal overload trip step actuator
        ctx.add(
            f'<line x1="{px - 9:.1f}" y1="{mid:.1f}" x2="{px - 4:.1f}" y2="{mid:.1f}" class="act"/>'
        )
        ctx.add(f'<path d="M {px - 9:.1f} {mid:.1f} h -3 v -6 h -5" class="sym" fill="none"/>')
    # terminal names: column k gets names[1+2k] (top) and names[2+2k] (bottom)
    for k, sx in enumerate((px, sx1)):
        if len(names) > 1 + 2 * k and names[1 + 2 * k]:
            _text(
                ctx,
                sx + 5,
                py + 3,
                names[1 + 2 * k],
                cls="pin-lbl",
                size=9.5,
                anchor="start",
                weight=500,
            )
        if len(names) > 2 + 2 * k and names[2 + 2 * k]:
            _text(
                ctx,
                sx + 5,
                y_bot - 4,
                names[2 + 2 * k],
                cls="pin-lbl",
                size=9.5,
                anchor="start",
                weight=500,
            )
    _text(ctx, sx1 + 12, mid + 4, comp.label, anchor="start")


def render_panel_button(ctx, comp) -> None:
    """Compact circular 2D panel pushbutton / control element indicator."""
    px, py = ctx.px(comp.x, comp.y)
    ctx.add(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="6" class="sym" fill="none"/>')
    ctx.add(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2.2" class="pin-dot"/>')
    _text(ctx, px + 12, py + 4, comp.label, anchor="start")


def render_sensor(ctx, comp) -> None:
    """IEC proximity / magnetic sensors: NO contact blade plus the
    diamond-in-square sensing head ganged by a dashed link.

    2-wire sensors expose the switched pair on the blade column; the
    3-wire variants (7501/7513) add a supply pin at dx = 6 feeding the
    head.
    """
    code = comp.type_code
    px, py = ctx.px(comp.x, comp.y)
    names = _pin_names(comp)
    y_bot = _span_y_bot(ctx, comp)
    mid = (py + y_bot) / 2.0
    _contact_v(ctx, px, py, y_bot, nc=False)
    _pin(ctx, px, py)
    _pin(ctx, px, y_bot)
    # diamond-in-square sensing head left of the blade
    hx0 = px - 26.0
    ctx.add(
        f'<rect x="{hx0:.1f}" y="{mid - 8:.1f}" width="16" height="16" rx="0" class="sym" fill="none"/>'
    )
    ctx.add(
        f'<path d="M {hx0 + 8:.1f} {mid - 8:.1f} L {hx0 + 16:.1f} {mid:.1f} '
        f'L {hx0 + 8:.1f} {mid + 8:.1f} L {hx0:.1f} {mid:.1f} z" class="sym" fill="none"/>'
    )
    ctx.add(
        f'<line x1="{hx0 + 16:.1f}" y1="{mid:.1f}" x2="{px - 4:.1f}" y2="{mid:.1f}" class="act"/>'
    )
    if code in _SENSOR_3WIRE:
        tx = ctx.px(comp.x + 6.0, comp.y)[0]
        ctx.add(f'<line x1="{tx:.1f}" y1="{py:.1f}" x2="{tx:.1f}" y2="{mid - 4:.1f}" class="sym"/>')
        ctx.add(
            f'<line x1="{tx:.1f}" y1="{mid - 4:.1f}" x2="{hx0 + 16:.1f}" y2="{mid - 4:.1f}" class="sym"/>'
        )
        _pin(ctx, tx, py)
        if len(names) > 3 and names[3]:
            _text(
                ctx, tx + 4, py + 3, names[3], cls="pin-lbl", size=9.5, anchor="start", weight=500
            )
    if len(names) > 1 and names[1]:
        _text(ctx, px + 5, py + 3, names[1], cls="pin-lbl", size=9.5, anchor="start", weight=500)
    if len(names) > 2 and names[2]:
        _text(ctx, px + 5, y_bot - 4, names[2], cls="pin-lbl", size=9.5, anchor="start", weight=500)
    _text(ctx, px + (26.0 if code in _SENSOR_3WIRE else 14.0), mid + 4, comp.label, anchor="start")


def render_panel_breaker(ctx, comp) -> None:
    """3P+N molded-case circuit breaker 2D panel unit (6017).

    Draws the molded-case enclosure with the neutral tap at dx=-6 on the top
    row and three switched phase poles at dx=6/18/30 between the top/bottom
    terminal rows (dy=0/54), including IEC trip crosses and a dashed link.
    """
    py = ctx.px(comp.x, comp.y)[1]
    names = _pin_names(comp)
    y_bot = ctx.px(comp.x, comp.y + 54.0)[1]
    mid = (py + y_bot) / 2.0
    x0 = ctx.px(comp.x - 12.0, comp.y)[0]
    x1 = ctx.px(comp.x + 33.0, comp.y)[0]
    ctx.add(
        f'<rect x="{x0:.1f}" y="{py:.1f}" width="{x1 - x0:.1f}" '
        f'height="{y_bot - py:.1f}" rx="3" class="sym" fill="none"/>'
    )
    nx = ctx.px(comp.x - 6.0, comp.y)[0]
    _pin(ctx, nx, py)
    ctx.add(f'<line x1="{nx:.1f}" y1="{py:.1f}" x2="{nx:.1f}" y2="{mid + 10:.1f}" class="sym"/>')
    _text(
        ctx,
        nx - 4,
        py + 3,
        names[1] if len(names) > 1 and names[1] else "N",
        cls="pin-lbl",
        size=9.5,
        anchor="end",
        weight=500,
    )
    xs = []
    for k, dx in enumerate((6.0, 18.0, 30.0)):
        sx = ctx.px(comp.x + dx, comp.y)[0]
        xs.append(sx)
        ctx.add(f'<line x1="{sx:.1f}" y1="{py:.1f}" x2="{sx:.1f}" y2="{mid - 8:.1f}" class="sym"/>')
        ctx.add(
            f'<line x1="{sx - 3:.1f}" y1="{mid - 11:.1f}" x2="{sx + 3:.1f}" '
            f'y2="{mid - 5:.1f}" class="sym"/>'
        )
        ctx.add(
            f'<line x1="{sx - 3:.1f}" y1="{mid - 5:.1f}" x2="{sx + 3:.1f}" '
            f'y2="{mid - 11:.1f}" class="sym"/>'
        )
        ctx.add(
            f'<line x1="{sx:.1f}" y1="{mid + 8:.1f}" x2="{sx - 6:.1f}" '
            f'y2="{mid - 6:.1f}" class="sym"/>'
        )
        ctx.add(
            f'<line x1="{sx:.1f}" y1="{mid + 8:.1f}" x2="{sx:.1f}" y2="{y_bot:.1f}" class="sym"/>'
        )
        _pin(ctx, sx, py)
        _pin(ctx, sx, y_bot)
        if len(names) > 2 + k and names[2 + k]:
            _text(
                ctx, sx - 4, py + 3, names[2 + k], cls="pin-lbl", size=9.5, anchor="end", weight=500
            )
        if len(names) > 5 + k and names[5 + k]:
            _text(
                ctx,
                sx - 4,
                y_bot - 4,
                names[5 + k],
                cls="pin-lbl",
                size=9.5,
                anchor="end",
                weight=500,
            )
    link_x1 = xs[-1] + 14.0
    ctx.add(
        f'<line x1="{xs[0]:.1f}" y1="{mid:.1f}" x2="{link_x1:.1f}" y2="{mid:.1f}" class="act"/>'
    )
    ctx.add(
        f'<rect x="{xs[-1] + 5:.1f}" y="{mid - 3:.1f}" width="9" height="6" '
        f'rx="0" class="sym" fill="none"/>'
    )
    _text(ctx, link_x1 + 8, mid + 4, comp.label, anchor="start")


def render_contactor_panel(ctx, comp) -> None:
    """3-pole contactor 2D pictorial panel unit (7018).

    Draws a framed panel body with three main NO contact poles at dx=9/21/33
    (rows dy=0/72), a dashed mechanical link, and the coil terminals A1/A2 on
    the right side at dx=39 (dy=3/69) feeding a vertical coil box.
    """
    py = ctx.px(comp.x, comp.y)[1]
    names = _pin_names(comp)
    y_bot = ctx.px(comp.x, comp.y + 72.0)[1]
    mid = (py + y_bot) / 2.0
    x0 = ctx.px(comp.x - 12.0, comp.y)[0]
    x1 = ctx.px(comp.x + 33.0, comp.y)[0]
    ctx.add(
        f'<rect x="{x0:.1f}" y="{py:.1f}" width="{x1 - x0:.1f}" '
        f'height="{y_bot - py:.1f}" rx="3" class="sym" fill="none"/>'
    )
    xs = []
    for k, dx in enumerate((9.0, 21.0, 33.0)):
        sx = ctx.px(comp.x + dx, comp.y)[0]
        xs.append(sx)
        ctx.add(f'<line x1="{sx:.1f}" y1="{py:.1f}" x2="{sx:.1f}" y2="{mid - 8:.1f}" class="sym"/>')
        ctx.add(
            f'<line x1="{sx:.1f}" y1="{mid + 8:.1f}" x2="{sx:.1f}" y2="{y_bot:.1f}" class="sym"/>'
        )
        ctx.add(
            f'<line x1="{sx:.1f}" y1="{mid + 8:.1f}" x2="{sx - 7:.1f}" '
            f'y2="{mid - 8:.1f}" class="sym"/>'
        )
        _pin(ctx, sx, py)
        _pin(ctx, sx, y_bot)
        if len(names) > 3 + 2 * k and names[3 + 2 * k]:
            _text(
                ctx,
                sx + 4,
                py + 3,
                names[3 + 2 * k],
                cls="pin-lbl",
                size=9.5,
                anchor="start",
                weight=500,
            )
        if len(names) > 4 + 2 * k and names[4 + 2 * k]:
            _text(
                ctx,
                sx + 4,
                y_bot - 4,
                names[4 + 2 * k],
                cls="pin-lbl",
                size=9.5,
                anchor="start",
                weight=500,
            )
    ctx.add(f'<line x1="{xs[0]:.1f}" y1="{mid:.1f}" x2="{xs[-1]:.1f}" y2="{mid:.1f}" class="act"/>')
    cx = ctx.px(comp.x + 39.0, comp.y)[0]
    a1_y = ctx.px(comp.x + 39.0, comp.y + 3.0)[1]
    a2_y = ctx.px(comp.x + 39.0, comp.y + 69.0)[1]
    ctx.add(f'<line x1="{cx:.1f}" y1="{a1_y:.1f}" x2="{cx:.1f}" y2="{mid - 9:.1f}" class="sym"/>')
    ctx.add(f'<line x1="{cx:.1f}" y1="{mid + 9:.1f}" x2="{cx:.1f}" y2="{a2_y:.1f}" class="sym"/>')
    ctx.add(
        f'<rect x="{cx - 5:.1f}" y="{mid - 9:.1f}" width="10" height="18" '
        f'rx="0" class="sym" fill="none"/>'
    )
    _pin(ctx, cx, a1_y)
    _pin(ctx, cx, a2_y)
    if len(names) > 1 and names[1]:
        _text(ctx, cx - 4, a1_y + 3, names[1], cls="pin-lbl", size=9.5, anchor="end", weight=500)
    if len(names) > 2 and names[2]:
        _text(ctx, cx - 4, a2_y - 4, names[2], cls="pin-lbl", size=9.5, anchor="end", weight=500)
    _text(ctx, x0, py - 6, comp.label, anchor="start")


def render_control_block(ctx, comp) -> None:
    """2D pictorial pushbutton / control block (8100).

    Left column terminals .1/.2 at dx=6 form the NC contact, right column
    .3/.4 at dx=15 form the NO contact; a panel actuator on the left gangs
    both blades with a dashed mechanical link.
    """
    py = ctx.px(comp.x, comp.y)[1]
    names = _pin_names(comp)
    y_bot = ctx.px(comp.x, comp.y + 27.0)[1]
    mid = (py + y_bot) / 2.0
    x_left = ctx.px(comp.x + 6.0, comp.y)[0]
    x_right = ctx.px(comp.x + 15.0, comp.y)[0]
    body_x0 = ctx.px(comp.x - 18.0, comp.y)[0]
    body_x1 = ctx.px(comp.x + 2.0, comp.y)[0]
    ctx.add(
        f'<rect x="{body_x0:.1f}" y="{py:.1f}" width="{body_x1 - body_x0:.1f}" '
        f'height="{y_bot - py:.1f}" rx="3" class="sym" fill="none"/>'
    )
    _contact_v(ctx, x_left, py, y_bot, nc=True)
    _contact_v(ctx, x_right, py, y_bot, nc=False)
    acx = (body_x0 + body_x1) / 2.0
    ctx.add(f'<circle cx="{acx:.1f}" cy="{mid:.1f}" r="16" class="sym" fill="none"/>')
    ctx.add(f'<circle cx="{acx:.1f}" cy="{mid:.1f}" r="5" class="pin-dot"/>')
    ctx.add(
        f'<line x1="{acx + 16:.1f}" y1="{mid:.1f}" x2="{x_right:.1f}" y2="{mid:.1f}" class="act"/>'
    )
    for sx in (x_left, x_right):
        _pin(ctx, sx, py)
        _pin(ctx, sx, y_bot)
    labels = (
        (x_left - 4, py - 5, names[1] if len(names) > 1 else ".1", "end"),
        (x_right + 4, py - 5, names[2] if len(names) > 2 else ".3", "start"),
        (x_left - 4, y_bot + 11, names[3] if len(names) > 3 else ".2", "end"),
        (x_right + 4, y_bot + 11, names[4] if len(names) > 4 else ".4", "start"),
    )
    for tx, ty, label, anchor in labels:
        if label:
            _text(ctx, tx, ty, label, cls="pin-lbl", size=9.5, anchor=anchor, weight=500)
    _text(ctx, acx, py - 5, comp.label)


def render_phase_monitor(ctx, comp) -> None:
    """Phase-failure relay / voltage monitor (9041, RFF).

    Compact monitor body with three top-row phase-sense terminals L1/L2/L3
    at dx=0/6/12 leading into three phase indicator circles.
    """
    py = ctx.px(comp.x, comp.y)[1]
    names = _pin_names(comp)
    y_top = ctx.px(comp.x, comp.y + 2.0)[1]
    y_bot = ctx.px(comp.x, comp.y + 12.0)[1]
    x0 = ctx.px(comp.x - 12.0, comp.y)[0]
    x1 = ctx.px(comp.x + 15.0, comp.y)[0]
    ctx.add(
        f'<rect x="{x0:.1f}" y="{y_top:.1f}" width="{x1 - x0:.1f}" '
        f'height="{y_bot - y_top:.1f}" rx="2" class="sym" fill="none"/>'
    )
    mid = (y_top + y_bot) / 2.0
    for k, dx in enumerate((0.0, 6.0, 12.0)):
        sx = ctx.px(comp.x + dx, comp.y)[0]
        ctx.add(f'<line x1="{sx:.1f}" y1="{py:.1f}" x2="{sx:.1f}" y2="{y_top:.1f}" class="sym"/>')
        ctx.add(f'<circle cx="{sx:.1f}" cy="{mid:.1f}" r="3" class="sym" fill="none"/>')
        _pin(ctx, sx, py)
        if len(names) > 1 + k and names[1 + k]:
            _text(ctx, sx, py - 5, names[1 + k], cls="pin-lbl", size=9.5, weight=500)
    _text(ctx, x1 + 8, mid + 4, comp.label, anchor="start")
