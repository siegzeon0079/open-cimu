"""Pure SVG relay, pushbutton, solenoid, and pilot-lamp glyphs."""

from __future__ import annotations

from open_cimu.svg_iec_common import (
    pin_names,
    svg_contact,
    svg_contact_v,
    svg_mushroom_actuator_v,
    svg_pin,
    svg_pushbutton_actuator_v,
    svg_roller_actuator_v,
    svg_text,
    svg_timer_arc,
)


def _render_aux_contact(ctx, comp) -> None:
    """Auxiliary / timer / pushbutton / overload contacts. Orientation
    follows the symbol box: a box reaching right of the anchor is a
    horizontal device, anything else is vertical."""
    code = comp.type_code
    px, py = ctx.px(comp.x, comp.y)
    names = pin_names(comp)
    nc = code in ("7001", "7005", "7006", "7009", "8001", "8017")
    timer = code in ("7004", "7005", "7006", "7007", "7008", "7009")
    off_delay = code in ("7008", "7009")
    thermal = code in ("8016", "8017")
    horizontal = comp.bx + comp.w >= 12.0
    if horizontal:
        x1 = ctx.px(comp.x + comp.bx + comp.w, comp.y)[0]
        if x1 <= px + 8.0:
            x1 = px + 48.0
        mid = (px + x1) / 2.0
        svg_contact(ctx, px, py, x1, nc=nc)
        svg_pin(ctx, px, py)
        svg_pin(ctx, x1, py)
        if timer:
            svg_timer_arc(ctx, mid, py - 8, off_delay)
        if code == "8001":  # pushbutton actuator above the blade
            ctx.add(
                f'<rect x="{mid - 4:.1f}" y="{py - 15:.1f}" width="8" height="6" '
                f'rx="1" class="sym" fill="none"/>'
            )
            ctx.add(
                f'<line x1="{mid:.1f}" y1="{py - 9:.1f}" x2="{mid:.1f}" y2="{py - 3:.1f}" class="act"/>'
            )
            ctx.add(
                f'<line x1="{mid:.1f}" y1="{py - 19:.1f}" x2="{mid:.1f}" y2="{py - 29:.1f}" class="sym"/>'
            )
        if thermal:  # thermal overload marker at the fixed contact
            ctx.add(
                f'<rect x="{mid - 2:.1f}" y="{py - 9:.1f}" width="9" height="5" rx="0" class="sym" fill="none"/>'
            )
        if len(names) > 1 and names[1]:
            svg_text(
                ctx, px - 4, py + 14, names[1], cls="pin-lbl", size=9.5, anchor="end", weight=500
            )
        if len(names) > 2 and names[2]:
            svg_text(
                ctx, x1 + 4, py + 14, names[2], cls="pin-lbl", size=9.5, anchor="start", weight=500
            )
        svg_text(
            ctx, mid, py - 20 if code == "8001" else py - 12, comp.label, cls="var-lbl", size=10.5
        )
    else:
        y_bot = ctx.px(comp.x, comp.y + comp.by + comp.h)[1]
        if y_bot <= py + 8.0:
            y_bot = py + 48.0
        mid = (py + y_bot) / 2.0
        svg_contact_v(ctx, px, py, y_bot, nc=nc)
        svg_pin(ctx, px, py)
        svg_pin(ctx, px, y_bot)
        if timer:
            svg_timer_arc(ctx, px, mid - 11, off_delay)
        if code == "8001":
            svg_pushbutton_actuator_v(ctx, px, mid)
        if thermal:  # thermal overload marker beside the blade
            ctx.add(
                f'<rect x="{px - 2:.1f}" y="{mid - 8:.1f}" width="9" height="5" rx="0" class="sym" fill="none"/>'
            )
        if len(names) > 1 and names[1]:
            svg_text(
                ctx, px + 5, py + 3, names[1], cls="pin-lbl", size=9.5, anchor="start", weight=500
            )
        if len(names) > 2 and names[2]:
            svg_text(
                ctx,
                px + 5,
                y_bot - 4,
                names[2],
                cls="pin-lbl",
                size=9.5,
                anchor="start",
                weight=500,
            )
        svg_text(ctx, px + 14, mid + 4, comp.label, cls="var-lbl", anchor="start")


def _render_pushbutton(ctx, comp) -> None:
    """Vertical pushbuttons (8000 NO, 8004/8009/8013 NC, 8008 NO timer), the
    roller limit switches (8012 NO, 8013 NC), and the mushroom-cap emergency
    stop (8005 NC): switch blade + actuator."""
    code = comp.type_code
    px, py = ctx.px(comp.x, comp.y)
    y_bot = ctx.px(comp.x, comp.y + comp.by + comp.h)[1]
    mid = (py + y_bot) / 2.0
    svg_contact_v(ctx, px, py, y_bot, nc=code in ("8004", "8005", "8009", "8013"))
    if code == "8005":
        svg_mushroom_actuator_v(ctx, px, mid)
    elif code in ("8009", "8012", "8013"):
        svg_roller_actuator_v(ctx, px, mid)
    else:
        svg_pushbutton_actuator_v(ctx, px, mid)
    svg_pin(ctx, px, py)
    svg_pin(ctx, px, y_bot)
    svg_text(ctx, px + 5, mid + 4, comp.label, cls="var-lbl", anchor="start")


def _render_coil_box(ctx, comp) -> None:
    """IEC rectangular coil box (A1/A2); timer coils add the X-box (TON,
    9004) / filled-box (TOF, 9005) marker inside."""
    code = comp.type_code
    px, py = ctx.px(comp.x, comp.y)
    names = pin_names(comp)
    y_bot = ctx.px(comp.x, comp.y + comp.by + comp.h)[1]
    if y_bot <= py + 8.0:
        y_bot = py + 48.0
    mid = (py + y_bot) / 2.0
    ctx.add(
        f'<rect x="{px - 10:.1f}" y="{mid - 9:.1f}" width="20" height="18" rx="0" class="sym" fill="none"/>'
    )
    ctx.add(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{px:.1f}" y2="{mid - 9:.1f}" class="sym"/>')
    ctx.add(f'<line x1="{px:.1f}" y1="{mid + 9:.1f}" x2="{px:.1f}" y2="{y_bot:.1f}" class="sym"/>')
    if code == "9004":
        ctx.add(
            f'<rect x="{px - 5:.1f}" y="{mid - 5:.1f}" width="10" height="10" rx="0" class="sym" fill="none"/>'
        )
        ctx.add(
            f'<line x1="{px - 5:.1f}" y1="{mid - 5:.1f}" x2="{px + 5:.1f}" y2="{mid + 5:.1f}" class="sym"/>'
        )
        ctx.add(
            f'<line x1="{px - 5:.1f}" y1="{mid + 5:.1f}" x2="{px + 5:.1f}" y2="{mid - 5:.1f}" class="sym"/>'
        )
    elif code == "9005":
        ctx.add(
            f'<rect x="{px - 5:.1f}" y="{mid - 5:.1f}" width="10" height="10" rx="0" class="pin-dot"/>'
        )
    if len(names) > 1 and names[1]:
        svg_text(ctx, px - 13, py + 3, names[1], cls="pin-lbl", size=9.5, anchor="end", weight=500)
    if len(names) > 2 and names[2]:
        svg_text(
            ctx, px - 13, y_bot - 4, names[2], cls="pin-lbl", size=9.5, anchor="end", weight=500
        )
    svg_text(ctx, px + 14, mid + 4, comp.label, cls="var-lbl", anchor="start")
    svg_pin(ctx, px, py)
    svg_pin(ctx, px, y_bot)


def _render_solenoid(ctx, comp) -> None:
    """Solenoid valve coil (9003): square coil with A1/A2 pins."""
    px, py = ctx.px(comp.x, comp.y)
    y_bot = ctx.px(comp.x, comp.y + comp.by + comp.h)[1]
    mid = (py + y_bot) / 2.0
    ctx.add(
        f'<rect x="{px - 7:.1f}" y="{mid - 7:.1f}" width="14" height="14" rx="1.5" '
        f'class="sym" fill="none"/>'
    )
    ctx.add(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{px:.1f}" y2="{mid - 7:.1f}" class="sym"/>')
    ctx.add(f'<line x1="{px:.1f}" y1="{mid + 7:.1f}" x2="{px:.1f}" y2="{y_bot:.1f}" class="sym"/>')
    svg_pin(ctx, px, py)
    svg_pin(ctx, px, y_bot)
    svg_text(ctx, px + 10, mid + 4, comp.label, cls="var-lbl", anchor="start")


def _render_pilot_relay(ctx, comp) -> None:
    """Pilot relay / indicator lamps (9008, 9009 indicator, 9013 flashing):
    circle with the IEC X marker; the flashing lamp adds burst arrows."""
    code = comp.type_code
    px, py = ctx.px(comp.x, comp.y)
    names = pin_names(comp)
    y_bot = ctx.px(comp.x, comp.y + comp.by + comp.h)[1]
    mid = (py + y_bot) / 2.0
    r = 7.0
    ctx.add(f'<circle cx="{px:.1f}" cy="{mid:.1f}" r="{r}" class="sym" fill="none"/>')
    k = r * 0.7071
    ctx.add(
        f'<line x1="{px - k:.1f}" y1="{mid - k:.1f}" x2="{px + k:.1f}" y2="{mid + k:.1f}" class="sym"/>'
    )
    ctx.add(
        f'<line x1="{px - k:.1f}" y1="{mid + k:.1f}" x2="{px + k:.1f}" y2="{mid - k:.1f}" class="sym"/>'
    )
    ctx.add(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{px:.1f}" y2="{mid - r:.1f}" class="sym"/>')
    ctx.add(f'<line x1="{px:.1f}" y1="{mid + r:.1f}" x2="{px:.1f}" y2="{y_bot:.1f}" class="sym"/>')
    if code == "9013":  # flashing lamp: IEC burst arrows at the top-right rim
        ctx.add(
            f'<line x1="{px + 6:.1f}" y1="{mid - 13:.1f}" x2="{px + 12:.1f}" y2="{mid - 19:.1f}" class="sym"/>'
        )
        ctx.add(
            f'<line x1="{px + 12:.1f}" y1="{mid - 19:.1f}" x2="{px + 8:.1f}" y2="{mid - 19:.1f}" class="sym"/>'
        )
        ctx.add(
            f'<line x1="{px + 12:.1f}" y1="{mid - 19:.1f}" x2="{px + 12:.1f}" y2="{mid - 15:.1f}" class="sym"/>'
        )
    if len(names) > 1 and names[1]:
        svg_text(ctx, px - 13, py + 3, names[1], cls="pin-lbl", size=9.5, anchor="end", weight=500)
    if len(names) > 2 and names[2]:
        svg_text(
            ctx, px - 13, y_bot - 4, names[2], cls="pin-lbl", size=9.5, anchor="end", weight=500
        )
    svg_pin(ctx, px, py)
    svg_pin(ctx, px, y_bot)
    svg_text(ctx, px + 12, mid + 4, comp.label, cls="var-lbl", anchor="start")
