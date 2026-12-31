"""Pure SVG motor, fuse, breaker, and multi-pole power glyphs."""

from __future__ import annotations

from open_cimu.svg_iec_common import pin_names, svg_contact, svg_contact_v, svg_pin, svg_text


def _render_motor_2term(ctx, comp) -> None:
    """2-terminal motor (1002): circle + M/~ glyph with U1/V1 pins."""
    px, py = ctx.px(comp.x, comp.y)
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    cx, cy, r = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0, min(bx1 - bx0, by1 - by0) / 2.0
    ctx.add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" class="sym" fill="none"/>')
    svg_text(ctx, cx, cy + 2, "M", cls="var-lbl", size=13, weight=700)
    svg_text(ctx, cx, cy + r / 2.0 + 6, "~", cls="pin-lbl", size=10, weight=500)
    svg_text(ctx, cx, by1 + 12, comp.label, cls="var-lbl")
    # Exact motor pins: U1=(0,0), V1=(12,0)
    v_pin = ctx.px(comp.x + 12, comp.y)
    svg_pin(ctx, px, py)
    svg_pin(ctx, v_pin[0], py)


def _render_motor_3phase(ctx, comp) -> None:
    """3-phase motors (1000 squirrel-cage, 1001 star-delta).

    The M / 3~ circle is centered under the U1/V1/W1 terminal row (aligned
    with V1); phase leads tie U1/V1/W1 to the top arc, W2/U2/V2 (1001 only)
    to the bottom arc, and PE to the right side of the housing.
    """
    code = comp.type_code
    py = ctx.px(comp.x, comp.y)[1]
    names = pin_names(comp)
    cx = ctx.px(comp.x + 6.0, comp.y)[0]
    r = 40.0
    if code == "1001":
        y_low = ctx.px(comp.x, comp.y + 24.0)[1]
        cy = (py + y_low) / 2.0
    else:
        y_low = None
        cy = py + 10.0 + r
    ctx.add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" class="sym" fill="none"/>')
    svg_text(ctx, cx, cy + 4, "M", cls="var-lbl", size=13, weight=700)
    svg_text(ctx, cx, cy + r / 2.0 + 6, "3~", cls="pin-lbl", size=10, weight=500)
    # Top terminal row: U1 V1 W1 PE at dx = 0, 6, 12, 18
    for k, dx in enumerate((0.0, 6.0, 12.0, 18.0)):
        tx = ctx.px(comp.x + dx, comp.y)[0]
        svg_pin(ctx, tx, py)
        if len(names) > 1 + k and names[1 + k]:
            svg_text(ctx, tx, py - 8, names[1 + k], cls="pin-lbl", size=9.5, weight=500)
        off = tx - cx
        if off * off < r * r:  # U1/V1/W1: lead straight down to the top arc
            arc_y = cy - (r * r - off * off) ** 0.5
            ctx.add(
                f'<line x1="{tx:.1f}" y1="{py:.1f}" x2="{tx:.1f}" y2="{arc_y:.1f}" class="sym"/>'
            )
        else:  # PE: tie cleanly to the right side of the housing
            ctx.add(f'<line x1="{tx:.1f}" y1="{py:.1f}" x2="{tx:.1f}" y2="{cy:.1f}" class="sym"/>')
            ctx.add(
                f'<line x1="{cx + r:.1f}" y1="{cy:.1f}" x2="{tx:.1f}" y2="{cy:.1f}" class="sym"/>'
            )
    if code == "1001":
        # Bottom terminal row: W2 U2 V2 at dx = 0, 6, 12
        for k, dx in enumerate((0.0, 6.0, 12.0)):
            tx = ctx.px(comp.x + dx, comp.y)[0]
            svg_pin(ctx, tx, y_low)
            if len(names) > 5 + k and names[5 + k]:
                svg_text(ctx, tx, y_low + 12, names[5 + k], cls="pin-lbl", size=9.5, weight=500)
            off = tx - cx
            arc_y = cy + (r * r - off * off) ** 0.5
            ctx.add(
                f'<line x1="{tx:.1f}" y1="{y_low:.1f}" x2="{tx:.1f}" y2="{arc_y:.1f}" class="sym"/>'
            )
        label_y = y_low + 28.0
    else:
        label_y = cy + r + 18.0
    svg_text(ctx, cx, label_y, comp.label, cls="var-lbl")


def _render_multipole_power(ctx, comp) -> None:
    """Multi-pole vertical power devices: poles at dx = 0, 6, ... with
    terminal rows at dy = 0 (top) and dy = by+h (bottom).

    ``2000`` draws 2 and ``2001``/``2008`` 3 NO switch-blade poles (plus
    the dashed mechanical link), ``5001``/``5002`` the 2-pole fuse holders,
    ``5003``/``5008`` the 3-pole fuse holders, and ``6007`` the bimetallic
    heater with the conductor stepping around it.
    """
    code = comp.type_code
    poles = 2 if code in ("2000", "5001", "5002") else 3
    py = ctx.px(comp.x, comp.y)[1]
    names = pin_names(comp)
    span = comp.by + comp.h
    if span < 8.0:
        span = 12.0
    y_bot = ctx.px(comp.x, comp.y + span)[1]
    mid = (py + y_bot) / 2.0
    xs = [ctx.px(comp.x + 6.0 * k, comp.y)[0] for k in range(poles)]
    for k, sx in enumerate(xs):
        if code in ("2001", "2008"):
            svg_contact_v(ctx, sx, py, y_bot, nc=False)
        elif code in ("5001", "5002", "5003", "5008"):
            ctx.add(
                f'<line x1="{sx:.1f}" y1="{py:.1f}" x2="{sx:.1f}" y2="{mid - 10:.1f}" class="sym"/>'
            )
            ctx.add(
                f'<line x1="{sx:.1f}" y1="{mid + 10:.1f}" x2="{sx:.1f}" y2="{y_bot:.1f}" class="sym"/>'
            )
            ctx.add(
                f'<rect x="{sx - 5:.1f}" y="{mid - 10:.1f}" width="10" height="20" rx="0" class="sym" fill="none"/>'
            )
            ctx.add(
                f'<line x1="{sx:.1f}" y1="{mid - 10:.1f}" x2="{sx:.1f}" y2="{mid + 10:.1f}" class="sym"/>'
            )
        else:  # 6007 thermal overload: 3-sided bimetallic heater bump
            ctx.add(
                f'<line x1="{sx:.1f}" y1="{py:.1f}" x2="{sx:.1f}" y2="{mid - 10:.1f}" class="sym"/>'
            )
            ctx.add(
                f'<line x1="{sx:.1f}" y1="{mid + 10:.1f}" x2="{sx:.1f}" y2="{y_bot:.1f}" class="sym"/>'
            )
            # heater bump: top, right, bottom sides (open toward the conductor)
            ctx.add(
                f'<path d="M {sx - 5:.1f} {mid - 10:.1f} h 10 v 20 h -10" class="sym" fill="none"/>'
            )
            # conductor detour: top lead -> left -> down -> right -> bottom lead
            ctx.add(f'<path d="M {sx:.1f} {mid - 10:.1f} h -5 v 20 h 5" class="sym" fill="none"/>')
        svg_pin(ctx, sx, py)
        svg_pin(ctx, sx, y_bot)
        if len(names) > 1 + k and names[1 + k]:
            svg_text(ctx, sx, py - 6, names[1 + k], cls="pin-lbl", size=9.5, weight=500)
        if len(names) > 1 + poles + k and names[1 + poles + k]:
            svg_text(ctx, sx, y_bot + 12, names[1 + poles + k], cls="pin-lbl", size=9.5, weight=500)
    if code in ("2000", "2001", "2008"):  # dashed mechanical link across the poles
        ctx.add(
            f'<line x1="{xs[0]:.1f}" y1="{mid:.1f}" x2="{xs[-1]:.1f}" y2="{mid:.1f}" class="act"/>'
        )
    svg_text(ctx, xs[-1] + 8, mid + 4, comp.label, cls="var-lbl", anchor="start")


def _render_1pole_power(ctx, comp) -> None:
    """1-pole horizontal power devices: pins at (0,0) and (bx+w, 0).

    2006 draws the NO switch-blade contact; 5000 the IEC fuse rectangle.
    """
    code = comp.type_code
    px, py = ctx.px(comp.x, comp.y)
    names = pin_names(comp)
    x1 = ctx.px(comp.x + comp.bx + comp.w, comp.y)[0]
    if x1 <= px + 8.0:
        x1 = px + 48.0
    mid = (px + x1) / 2.0
    if code == "2006":
        svg_contact(ctx, px, py, x1, nc=False)
    else:  # IEC fuse: rectangle with the conductor through-line
        ctx.add(
            f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{mid - 10:.1f}" y2="{py:.1f}" class="sym"/>'
        )
        ctx.add(
            f'<line x1="{mid + 10:.1f}" y1="{py:.1f}" x2="{x1:.1f}" y2="{py:.1f}" class="sym"/>'
        )
        ctx.add(
            f'<rect x="{mid - 10:.1f}" y="{py - 6:.1f}" width="20" height="12" rx="0" class="sym" fill="none"/>'
        )
        ctx.add(
            f'<line x1="{mid - 10:.1f}" y1="{py:.1f}" x2="{mid + 10:.1f}" y2="{py:.1f}" class="sym"/>'
        )
    svg_pin(ctx, px, py)
    svg_pin(ctx, x1, py)
    if len(names) > 1 and names[1]:
        svg_text(ctx, px, py + 14, names[1], cls="pin-lbl", size=9.5, weight=500)
    if len(names) > 2 and names[2]:
        svg_text(ctx, x1, py + 14, names[2], cls="pin-lbl", size=9.5, weight=500)
    svg_text(ctx, mid, py - 12, comp.label, cls="var-lbl", size=10.5)
