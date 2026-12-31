"""Pure SVG timer, counter, machine, and power-equipment glyphs."""

from __future__ import annotations

from open_cimu.svg_automation_common import _MACHINE_KIND, _fn_box, _pin, _pin_names, _text


def _render_ladder_timer(ctx, comp) -> None:
    """Ladder timer blocks 10067/10068/10069: IN -> Q with time base + preset.

    Verified geometry (e.g. record 279 of the tank-control corpus): anchor
    ``IN=(x, y)``, output ``Q=(x+15, y+6)``, box ``(-3, -9, 21, 15)``.
    """
    px, py = ctx.px(comp.x, comp.y)
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    q_pin = ctx.px(comp.x + 15, comp.y + 6)
    _fn_box(ctx, bx0, by0, bx1, by1, "TIMER")
    ctx.add(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{bx0:.1f}" y2="{py:.1f}" class="sym"/>')
    ctx.add(
        f'<line x1="{bx1:.1f}" y1="{q_pin[1]:.1f}" x2="{q_pin[0]:.1f}" '
        f'y2="{q_pin[1]:.1f}" class="sym"/>'
    )
    _text(ctx, px - 4, py + 3, "IN", cls="pin-lbl", size=10.5, anchor="end", weight=500)
    _text(
        ctx, q_pin[0] + 4, q_pin[1] + 3, "Q", cls="pin-lbl", size=10.5, anchor="start", weight=500
    )
    params = comp.params or {}
    pt = params.get("preset", "")
    tb = params.get("time_base", "")
    body = f"PT={pt}" if pt else "PT=?"
    if tb:
        body += f" TB={tb}"
    _text(ctx, (bx0 + bx1) / 2.0, by1 - 4, body, cls="pin-lbl", size=10.5, weight=500)
    _text(ctx, (bx0 + bx1) / 2.0, by0 - 5, comp.label, cls="inst-lbl", size=10.5)
    _pin(ctx, px, py)
    _pin(ctx, q_pin[0], q_pin[1])


def _render_ladder_counter(ctx, comp) -> None:
    """Ladder counter block 10063: R/C/D inputs, Q output, preset/accum."""
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    mid_x, mid_y = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0
    _fn_box(ctx, bx0, by0, bx1, by1, "COUNTER")
    params = comp.params or {}
    # Input pin tags stacked along the left inner edge, Q on the right edge
    for name, ty in (
        (params.get("r", "R"), mid_y - 18.0),
        (params.get("c", "C"), mid_y - 2.0),
        (params.get("d", "D"), mid_y + 14.0),
    ):
        _text(ctx, bx0 + 12, ty, name or "?", cls="pin-lbl", size=9.5, anchor="start", weight=500)
    _text(
        ctx,
        bx1 - 12,
        mid_y - 2.0,
        params.get("q", "Q"),
        cls="pin-lbl",
        size=9.5,
        anchor="end",
        weight=500,
    )
    pv = params.get("preset", "")
    cv = params.get("accum", "")
    body = f"PV={pv}" if pv else "PV=?"
    if cv:
        body += f" CV={cv}"
    _text(ctx, mid_x, by1 - 6, body, cls="pin-lbl", size=9.5, weight=500)
    _text(ctx, mid_x, by0 - 5, comp.label, cls="inst-lbl", size=10.5)


def _render_machine(ctx, comp) -> None:
    """IEC 60617 rotating machine: circle + M/G letter + current marker.

    Terminal tags come from the record's pin subfields: PE ties to the right
    side, the remaining tags split top/bottom rows around the circle.
    """
    letter, marker = _MACHINE_KIND[comp.type_code]
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    cx, cy = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0
    r = max(8.0, min(bx1 - bx0, by1 - by0) / 2.0 - 8.0)
    ctx.add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" class="sym" fill="none"/>')
    _text(ctx, cx, cy + 2, letter, cls="var-lbl", size=13, weight=700)
    _text(ctx, cx, cy + r / 2.0 + 6, marker, cls="pin-lbl", size=10, weight=500)
    names = [n for n in _pin_names(comp) if n != "PE"]
    top, bottom = names[: (len(names) + 1) // 2], names[(len(names) + 1) // 2 :]
    for row, ry in ((top, by0 - 6), (bottom, by1 + 12)):
        for k, name in enumerate(row):
            tx = bx0 + (bx1 - bx0) * ((k + 1) / (len(row) + 1)) if row else bx0
            _text(ctx, tx, ry, name, cls="pin-lbl", size=9.5, weight=500)
    if "PE" in _pin_names(comp):
        _text(ctx, bx1 + 6, cy + 3, "PE", cls="pin-lbl", size=9.5, anchor="start", weight=500)
    _text(ctx, cx, by0 - 18, comp.label, cls="var-lbl", size=11.5)


def _render_resistor_bank(ctx, comp) -> None:
    """3-phase resistor bank 1051: one IEC resistor rectangle per phase."""
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    names = _pin_names(comp)
    top, bottom = names[:3], names[3:6]
    step = (bx1 - bx0) / 4.0
    for k in range(3):
        tx = bx0 + step * (k + 1)
        ctx.add(
            f'<rect x="{tx - 7:.1f}" y="{(by0 + by1) / 2.0 - 7:.1f}" width="14" height="14" '
            f'rx="0" class="sym" fill="none"/>'
        )
        ctx.add(
            f'<line x1="{tx:.1f}" y1="{by0:.1f}" x2="{tx:.1f}" y2="{(by0 + by1) / 2.0 - 7:.1f}" class="sym"/>'
        )
        ctx.add(
            f'<line x1="{tx:.1f}" y1="{(by0 + by1) / 2.0 + 7:.1f}" x2="{tx:.1f}" y2="{by1:.1f}" class="sym"/>'
        )
        _text(ctx, tx, by0 - 6, top[k] if k < len(top) else "", cls="pin-lbl", size=9.5, weight=500)
        _text(
            ctx,
            tx,
            by1 + 12,
            bottom[k] if k < len(bottom) else "",
            cls="pin-lbl",
            size=9.5,
            weight=500,
        )
    _text(ctx, (bx0 + bx1) / 2.0, by0 - 18, comp.label, cls="var-lbl", size=11.5)


def _render_autotransformer(ctx, comp) -> None:
    """3-phase autotransformer 1052: one tapped inductor column per phase."""
    px, py = ctx.px(comp.x, comp.y)
    names = _pin_names(comp)  # 1/4/7 top taps, 2/5/8 mid taps, 3/6/9 bottom
    top, mid, bottom = names[:3], names[3:6], names[6:9]
    col = 18.0
    base_x = px - col
    top_y, bot_y = py - 36.0, py + 36.0
    for k in range(3):
        tx = base_x + col * k
        ctx.add(
            f'<line x1="{tx:.1f}" y1="{top_y:.1f}" x2="{tx:.1f}" y2="{bot_y:.1f}" class="sym"/>'
        )
        ctx.add(
            f'<rect x="{tx - 5:.1f}" y="{py - 10:.1f}" width="10" height="20" rx="0" '
            f'class="sym" fill="none"/>'
        )
        ctx.add(f'<line x1="{tx:.1f}" y1="{py:.1f}" x2="{tx + 8:.1f}" y2="{py:.1f}" class="sym"/>')
        _text(
            ctx, tx, top_y - 6, top[k] if k < len(top) else "", cls="pin-lbl", size=9.5, weight=500
        )
        _text(
            ctx,
            tx + 10,
            py + 3,
            mid[k] if k < len(mid) else "",
            cls="pin-lbl",
            size=9.5,
            anchor="start",
            weight=500,
        )
        _text(
            ctx,
            tx,
            bot_y + 12,
            bottom[k] if k < len(bottom) else "",
            cls="pin-lbl",
            size=9.5,
            weight=500,
        )
    _text(ctx, px, top_y - 18, comp.label, cls="var-lbl", size=11.5)


def _render_drive_controller(ctx, comp) -> None:
    """Drive controller 1061: function block with terminal tags + parameters."""
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    _fn_box(ctx, bx0, by0, bx1, by1, "CTRL", hdr_h=14.0)
    names = _pin_names(comp)
    top, bottom = names[: len(names) // 2], names[len(names) // 2 :]
    for row, ry in ((top, by0 + 26), (bottom, by1 - 16)):
        for k, name in enumerate(row):
            tx = bx0 + (bx1 - bx0) * ((k + 1) / (len(row) + 1)) if row else bx0
            _text(ctx, tx, ry, name, cls="pin-lbl", size=9.5, weight=500)
    if comp.tail_extra:
        _text(ctx, (bx0 + bx1) / 2.0, by1 - 4, comp.tail_extra, cls="pin-lbl", size=8.5, weight=500)
    _text(ctx, (bx0 + bx1) / 2.0, by0 - 5, comp.label, cls="inst-lbl", size=10.5)
