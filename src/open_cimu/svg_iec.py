"""Pure SVG IEC 60617 electromechanical symbol renderers.

Presentation-only glyph library: every renderer receives an opaque sheet
context (``ctx.px()`` / ``ctx.add()``) and a parsed component record, then
emits IEC 60617 vector primitives -- diagonal switch-blade contacts, coils,
motor circles, fuse bodies, bimetallic heater detours, pushbutton/roller/
mushroom actuators, timer umbrella arcs, breaker trip crosses, sensor
diamond heads, and L/N/PE power rails.

The module imports nothing but ``xml.sax.saxutils`` and its own split
helper ``svg_iec_extra`` (power/protection and control/sensor glyphs):
solvers, diagnostics, and cross-reference engines stay out by
construction, so the symbol set can be reasoned about (and tested) as
pure geometry.
"""

from __future__ import annotations

from xml.sax.saxutils import escape as xml_escape

from open_cimu.svg_iec_extra import (
    render_breaker,
    render_changeover,
    render_contactor_panel,
    render_control_block,
    render_panel_breaker,
    render_panel_button,
    render_phase_monitor,
    render_sensor,
    render_transformer_psu,
)

MONO = "ui-monospace, 'Cascadia Code', 'JetBrains Mono', Consolas, monospace"

# Single-pin rail role text + CSS class (3000 phase, 3001 neutral, 3002 PE)
_RAIL_LN = {"3000": ("L", "rail-l"), "3001": ("N", "rail-n"), "3002": ("PE", "rail-pe")}
# Default placeholder labels that never render on rails (they used to collide
# with adjacent fuse labels like F21/F22 on real sheets)
_PLACEHOLDER_LABELS = ("", "-X")
# Multi-terminal supply bar / rail codes -> (name, css class) rows at dx = 6*k
_SUPPLY_BAR_TERMINALS = {
    "3004": (("L1", "rail-l"), ("L2", "rail-l"), ("L3", "rail-l")),
    "3005": (("L1", "rail-l"), ("L2", "rail-l"), ("L3", "rail-l"), ("PE", "rail-pe")),
    "3007": (
        ("L1", "rail-l"),
        ("L2", "rail-l"),
        ("L3", "rail-l"),
        ("N", "rail-n"),
        ("PE", "rail-pe"),
    ),
    "3011": (("L1", "rail-l"), ("L2", "rail-l"), ("L3", "rail-l"), ("PE", "rail-pe")),
}


# ---------------------------------------------------------------------------
# Shared drawing primitives (also reused by the sheet renderer)
# ---------------------------------------------------------------------------

def svg_text(
    ctx,
    x: float,
    y: float,
    content: str,
    cls: str = "var-lbl",
    size: float = 11.5,
    anchor: str = "middle",
    weight: int = 600,
) -> None:
    txt = xml_escape(content.strip())
    if not txt:
        return
    ctx.add(
        f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" font-size="{size}" '
        f'font-family="{MONO}" text-anchor="{anchor}" font-weight="{weight}">{txt}</text>'
    )


def svg_pin(ctx, x: float, y: float) -> None:
    ctx.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.8" class="pin-dot"/>')


def pin_names(comp) -> list[str]:
    """Stripped terminal-name subfields of the type token (slot 2 onwards)."""
    return [p.strip() for p in comp.pin_labels]


def svg_contact(
    ctx, x0: float, y: float, x1: float, nc: bool, pin_gap: float = 4.0
) -> None:
    """IEC 60617 horizontal NO/NC contact between (x0, y) and (x1, y).

    A single diagonal blade hinges at the right pin and reaches up-left
    toward the left stationary contact: the gap stays open on NO, and on
    NC the blade tip rests on a short stationary bar at the fixed contact.
    """
    mid = (x0 + x1) / 2.0
    ctx.add(f'<line x1="{x0:.1f}" y1="{y:.1f}" x2="{mid - pin_gap:.1f}" y2="{y:.1f}" class="sym"/>')
    ctx.add(f'<line x1="{mid + pin_gap:.1f}" y1="{y:.1f}" x2="{x1:.1f}" y2="{y:.1f}" class="sym"/>')
    ctx.add(
        f'<line x1="{mid + pin_gap:.1f}" y1="{y:.1f}" x2="{mid - pin_gap:.1f}" '
        f'y2="{y - 6:.1f}" class="sym"/>'
    )
    if nc:
        ctx.add(
            f'<line x1="{mid - pin_gap:.1f}" y1="{y - 7:.1f}" x2="{mid - pin_gap:.1f}" '
            f'y2="{y + 3:.1f}" class="sym"/>'
        )


def svg_contact_v(
    ctx, x: float, y0: float, y1: float, nc: bool, pin_gap: float = 4.0
) -> None:
    """Vertical IEC 60617 NO/NC contact between (x, y0) and (x, y1).

    The top stationary stub runs down to the gap, the bottom stub runs up
    to the hinge, and one crisp diagonal blade leans up-left from the
    bottom pivot toward the top contact (open gap on NO; on NC the tip
    rests on a short horizontal stationary bar).
    """
    mid = (y0 + y1) / 2.0
    ctx.add(f'<line x1="{x:.1f}" y1="{y0:.1f}" x2="{x:.1f}" y2="{mid - pin_gap:.1f}" class="sym"/>')
    ctx.add(f'<line x1="{x:.1f}" y1="{mid + pin_gap:.1f}" x2="{x:.1f}" y2="{y1:.1f}" class="sym"/>')
    ctx.add(
        f'<line x1="{x:.1f}" y1="{mid + pin_gap:.1f}" x2="{x - 6:.1f}" '
        f'y2="{mid - pin_gap:.1f}" class="sym"/>'
    )
    if nc:
        ctx.add(
            f'<line x1="{x - 8:.1f}" y1="{mid - pin_gap:.1f}" x2="{x + 3:.1f}" '
            f'y2="{mid - pin_gap:.1f}" class="sym"/>'
        )


def svg_timer_arc(ctx, cx: float, base_y: float, off_delay: bool) -> None:
    """IEC timer-contact marker: umbrella arc over the movable blade.

    On-delay contacts carry the open arc; off-delay contacts close the arc
    with a base chord (filled-umbrella look).
    """
    ctx.add(
        f'<path d="M {cx - 7:.1f} {base_y:.1f} A 7 7 0 0 1 {cx + 7:.1f} '
        f'{base_y:.1f}" class="sym" fill="none"/>'
    )
    if off_delay:
        ctx.add(f'<line x1="{cx - 7:.1f}" y1="{base_y:.1f}" x2="{cx + 7:.1f}" y2="{base_y:.1f}" class="sym"/>')


def svg_pushbutton_actuator_v(ctx, x: float, mid: float) -> None:
    ctx.add(
        f'<rect x="{x - 15:.1f}" y="{mid - 3:.1f}" width="8" height="6" rx="1" class="sym" fill="none"/>'
    )
    ctx.add(f'<line x1="{x - 11:.1f}" y1="{mid:.1f}" x2="{x - 4:.1f}" y2="{mid:.1f}" class="act"/>')
    ctx.add(
        f'<line x1="{x - 19:.1f}" y1="{mid - 5:.1f}" x2="{x - 19:.1f}" y2="{mid + 5:.1f}" class="sym"/>'
    )


def svg_roller_actuator_v(ctx, x: float, mid: float) -> None:
    ctx.add(f'<line x1="{x - 11:.1f}" y1="{mid:.1f}" x2="{x - 4:.1f}" y2="{mid:.1f}" class="act"/>')
    ctx.add(f'<circle cx="{x - 15:.1f}" cy="{mid:.1f}" r="3.5" class="sym" fill="none"/>')


def svg_mushroom_actuator_v(ctx, x: float, mid: float) -> None:
    """IEC emergency-stop actuator: filled mushroom dome on a dashed stem."""
    ctx.add(f'<path d="M {x - 21:.1f} {mid:.1f} a 6 6 0 0 1 12 0 z" class="sym"/>')
    ctx.add(f'<line x1="{x - 15:.1f}" y1="{mid:.1f}" x2="{x - 4:.1f}" y2="{mid:.1f}" class="act"/>')


# ---------------------------------------------------------------------------
# IEC 60617 component renderers
# ---------------------------------------------------------------------------

def _render_graphic_annotation(ctx, comp) -> None:
    """Drawing graphics (1) / text-graphic annotations (8) / `20000` 2D/3D
    simulation markers: no electrical glyph and never a dashed fallback box
    — empty ``0``/``XXX`` placeholder markers render nothing at all, real
    text renders subtly (``XXX`` placeholders are also excluded from the
    sheet overflow bounds upstream)."""
    lbl = comp.label.strip()
    if lbl and lbl != "0" and lbl != "XXX":
        px, py = ctx.px(comp.x, comp.y)
        svg_text(ctx, px, py + 4, lbl, cls="pin-lbl", size=10.5, weight=500, anchor="start")


def _render_rail_ln(ctx, comp) -> None:
    """Single-pin L (3000) / N (3001) / PE (3002) power rails.

    The default ``-X`` placeholder label is suppressed so it never overlaps
    adjacent fuse labels; custom non-placeholder labels still render.
    """
    name, rcls = _RAIL_LN[comp.type_code]
    px, py = ctx.px(comp.x, comp.y)
    ctx.add(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2.6" class="{rcls}" fill="currentColor"/>')
    svg_text(ctx, px - 4, py + 4, name, cls=rcls, size=11.5, anchor="end")
    if comp.label.strip() not in _PLACEHOLDER_LABELS:
        svg_text(ctx, px + 24.0, py - 6, comp.label, cls="var-lbl", size=11.5)


def _render_supply_bar(ctx, comp) -> None:
    """Multi-terminal supply bars: 3-phase rails and supply bars.

    ``3004`` draws L1/L2/L3, ``3005``/``3011`` add PE, and ``3007`` adds the
    N terminal in between (terminals step by dx = 6). Phase/rail labels sit
    cleanly ABOVE the bar so they never overlap the bus bar or the vertical
    phase wire stubs dropping below it; the default ``-X`` placeholder label
    is suppressed so it never overlaps adjacent labels."""
    terminals = _SUPPLY_BAR_TERMINALS[comp.type_code]
    py = ctx.px(comp.x, comp.y)[1]
    bar_x0 = ctx.px(comp.x - 12.0, comp.y)[0]
    bar_x1 = ctx.px(comp.x + 6.0 * (len(terminals) - 1), comp.y)[0]
    ctx.add(
        f'<rect x="{bar_x0:.1f}" y="{py - 4:.1f}" width="{bar_x1 - bar_x0:.1f}" '
        f'height="8" rx="0" class="sym" fill="none"/>'
    )
    for k, (name, rcls) in enumerate(terminals):
        tx = ctx.px(comp.x + 6.0 * k, comp.y)[0]
        ctx.add(f'<circle cx="{tx:.1f}" cy="{py:.1f}" r="2.6" class="{rcls}" fill="currentColor"/>')
        svg_text(ctx, tx, py - 12, name, cls=rcls, size=9.5, weight=700)
    if comp.label.strip() not in _PLACEHOLDER_LABELS:
        svg_text(ctx, bar_x0, py - 8, comp.label, cls="var-lbl", size=11.5, anchor="start")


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
            ctx.add(f'<line x1="{tx:.1f}" y1="{py:.1f}" x2="{tx:.1f}" y2="{arc_y:.1f}" class="sym"/>')
        else:  # PE: tie cleanly to the right side of the housing
            ctx.add(f'<line x1="{tx:.1f}" y1="{py:.1f}" x2="{tx:.1f}" y2="{cy:.1f}" class="sym"/>')
            ctx.add(f'<line x1="{cx + r:.1f}" y1="{cy:.1f}" x2="{tx:.1f}" y2="{cy:.1f}" class="sym"/>')
    if code == "1001":
        # Bottom terminal row: W2 U2 V2 at dx = 0, 6, 12
        for k, dx in enumerate((0.0, 6.0, 12.0)):
            tx = ctx.px(comp.x + dx, comp.y)[0]
            svg_pin(ctx, tx, y_low)
            if len(names) > 5 + k and names[5 + k]:
                svg_text(ctx, tx, y_low + 12, names[5 + k], cls="pin-lbl", size=9.5, weight=500)
            off = tx - cx
            arc_y = cy + (r * r - off * off) ** 0.5
            ctx.add(f'<line x1="{tx:.1f}" y1="{y_low:.1f}" x2="{tx:.1f}" y2="{arc_y:.1f}" class="sym"/>')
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
            ctx.add(f'<line x1="{sx:.1f}" y1="{py:.1f}" x2="{sx:.1f}" y2="{mid - 10:.1f}" class="sym"/>')
            ctx.add(f'<line x1="{sx:.1f}" y1="{mid + 10:.1f}" x2="{sx:.1f}" y2="{y_bot:.1f}" class="sym"/>')
            ctx.add(f'<rect x="{sx - 5:.1f}" y="{mid - 10:.1f}" width="10" height="20" rx="0" class="sym" fill="none"/>')
            ctx.add(f'<line x1="{sx:.1f}" y1="{mid - 10:.1f}" x2="{sx:.1f}" y2="{mid + 10:.1f}" class="sym"/>')
        else:  # 6007 thermal overload: 3-sided bimetallic heater bump
            ctx.add(f'<line x1="{sx:.1f}" y1="{py:.1f}" x2="{sx:.1f}" y2="{mid - 10:.1f}" class="sym"/>')
            ctx.add(f'<line x1="{sx:.1f}" y1="{mid + 10:.1f}" x2="{sx:.1f}" y2="{y_bot:.1f}" class="sym"/>')
            # heater bump: top, right, bottom sides (open toward the conductor)
            ctx.add(
                f'<path d="M {sx - 5:.1f} {mid - 10:.1f} h 10 v 20 h -10" '
                f'class="sym" fill="none"/>'
            )
            # conductor detour: top lead -> left -> down -> right -> bottom lead
            ctx.add(
                f'<path d="M {sx:.1f} {mid - 10:.1f} h -5 v 20 h 5" '
                f'class="sym" fill="none"/>'
            )
        svg_pin(ctx, sx, py)
        svg_pin(ctx, sx, y_bot)
        if len(names) > 1 + k and names[1 + k]:
            svg_text(ctx, sx, py - 6, names[1 + k], cls="pin-lbl", size=9.5, weight=500)
        if len(names) > 1 + poles + k and names[1 + poles + k]:
            svg_text(ctx, sx, y_bot + 12, names[1 + poles + k], cls="pin-lbl", size=9.5, weight=500)
    if code in ("2000", "2001", "2008"):  # dashed mechanical link across the poles
        ctx.add(f'<line x1="{xs[0]:.1f}" y1="{mid:.1f}" x2="{xs[-1]:.1f}" y2="{mid:.1f}" class="act"/>')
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
        ctx.add(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{mid - 10:.1f}" y2="{py:.1f}" class="sym"/>')
        ctx.add(f'<line x1="{mid + 10:.1f}" y1="{py:.1f}" x2="{x1:.1f}" y2="{py:.1f}" class="sym"/>')
        ctx.add(f'<rect x="{mid - 10:.1f}" y="{py - 6:.1f}" width="20" height="12" rx="0" class="sym" fill="none"/>')
        ctx.add(f'<line x1="{mid - 10:.1f}" y1="{py:.1f}" x2="{mid + 10:.1f}" y2="{py:.1f}" class="sym"/>')
    svg_pin(ctx, px, py)
    svg_pin(ctx, x1, py)
    if len(names) > 1 and names[1]:
        svg_text(ctx, px, py + 14, names[1], cls="pin-lbl", size=9.5, weight=500)
    if len(names) > 2 and names[2]:
        svg_text(ctx, x1, py + 14, names[2], cls="pin-lbl", size=9.5, weight=500)
    svg_text(ctx, mid, py - 12, comp.label, cls="var-lbl", size=10.5)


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
            ctx.add(f'<line x1="{mid:.1f}" y1="{py - 9:.1f}" x2="{mid:.1f}" y2="{py - 3:.1f}" class="act"/>')
            ctx.add(f'<line x1="{mid:.1f}" y1="{py - 19:.1f}" x2="{mid:.1f}" y2="{py - 29:.1f}" class="sym"/>')
        if thermal:  # thermal overload marker at the fixed contact
            ctx.add(f'<rect x="{mid - 2:.1f}" y="{py - 9:.1f}" width="9" height="5" rx="0" class="sym" fill="none"/>')
        if len(names) > 1 and names[1]:
            svg_text(ctx, px - 4, py + 14, names[1], cls="pin-lbl", size=9.5, anchor="end", weight=500)
        if len(names) > 2 and names[2]:
            svg_text(ctx, x1 + 4, py + 14, names[2], cls="pin-lbl", size=9.5, anchor="start", weight=500)
        svg_text(ctx, mid, py - 20 if code == "8001" else py - 12, comp.label, cls="var-lbl", size=10.5)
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
            ctx.add(f'<rect x="{px - 2:.1f}" y="{mid - 8:.1f}" width="9" height="5" rx="0" class="sym" fill="none"/>')
        if len(names) > 1 and names[1]:
            svg_text(ctx, px + 5, py + 3, names[1], cls="pin-lbl", size=9.5, anchor="start", weight=500)
        if len(names) > 2 and names[2]:
            svg_text(ctx, px + 5, y_bot - 4, names[2], cls="pin-lbl", size=9.5, anchor="start", weight=500)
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
    ctx.add(f'<rect x="{px - 10:.1f}" y="{mid - 9:.1f}" width="20" height="18" rx="0" class="sym" fill="none"/>')
    ctx.add(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{px:.1f}" y2="{mid - 9:.1f}" class="sym"/>')
    ctx.add(f'<line x1="{px:.1f}" y1="{mid + 9:.1f}" x2="{px:.1f}" y2="{y_bot:.1f}" class="sym"/>')
    if code == "9004":
        ctx.add(f'<rect x="{px - 5:.1f}" y="{mid - 5:.1f}" width="10" height="10" rx="0" class="sym" fill="none"/>')
        ctx.add(f'<line x1="{px - 5:.1f}" y1="{mid - 5:.1f}" x2="{px + 5:.1f}" y2="{mid + 5:.1f}" class="sym"/>')
        ctx.add(f'<line x1="{px - 5:.1f}" y1="{mid + 5:.1f}" x2="{px + 5:.1f}" y2="{mid - 5:.1f}" class="sym"/>')
    elif code == "9005":
        ctx.add(f'<rect x="{px - 5:.1f}" y="{mid - 5:.1f}" width="10" height="10" rx="0" class="pin-dot"/>')
    if len(names) > 1 and names[1]:
        svg_text(ctx, px - 13, py + 3, names[1], cls="pin-lbl", size=9.5, anchor="end", weight=500)
    if len(names) > 2 and names[2]:
        svg_text(ctx, px - 13, y_bot - 4, names[2], cls="pin-lbl", size=9.5, anchor="end", weight=500)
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
    ctx.add(f'<line x1="{px - k:.1f}" y1="{mid - k:.1f}" x2="{px + k:.1f}" y2="{mid + k:.1f}" class="sym"/>')
    ctx.add(f'<line x1="{px - k:.1f}" y1="{mid + k:.1f}" x2="{px + k:.1f}" y2="{mid - k:.1f}" class="sym"/>')
    ctx.add(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{px:.1f}" y2="{mid - r:.1f}" class="sym"/>')
    ctx.add(f'<line x1="{px:.1f}" y1="{mid + r:.1f}" x2="{px:.1f}" y2="{y_bot:.1f}" class="sym"/>')
    if code == "9013":  # flashing lamp: IEC burst arrows at the top-right rim
        ctx.add(f'<line x1="{px + 6:.1f}" y1="{mid - 13:.1f}" x2="{px + 12:.1f}" y2="{mid - 19:.1f}" class="sym"/>')
        ctx.add(f'<line x1="{px + 12:.1f}" y1="{mid - 19:.1f}" x2="{px + 8:.1f}" y2="{mid - 19:.1f}" class="sym"/>')
        ctx.add(f'<line x1="{px + 12:.1f}" y1="{mid - 19:.1f}" x2="{px + 12:.1f}" y2="{mid - 15:.1f}" class="sym"/>')
    if len(names) > 1 and names[1]:
        svg_text(ctx, px - 13, py + 3, names[1], cls="pin-lbl", size=9.5, anchor="end", weight=500)
    if len(names) > 2 and names[2]:
        svg_text(ctx, px - 13, y_bot - 4, names[2], cls="pin-lbl", size=9.5, anchor="end", weight=500)
    svg_pin(ctx, px, py)
    svg_pin(ctx, px, y_bot)
    svg_text(ctx, px + 12, mid + 4, comp.label, cls="var-lbl", anchor="start")


_HANDLERS = {
    "1": _render_graphic_annotation,
    "2": _render_graphic_annotation,
    "3": _render_graphic_annotation,
    "4": _render_graphic_annotation,
    "5": _render_graphic_annotation,
    "6": _render_graphic_annotation,
    "8": _render_graphic_annotation,
    "20000": _render_graphic_annotation,
    "1000": _render_motor_3phase,
    "1001": _render_motor_3phase,
    "1002": _render_motor_2term,
    "2000": _render_multipole_power,
    "2001": _render_multipole_power,
    "2006": _render_1pole_power,
    "2008": _render_multipole_power,
    "3000": _render_rail_ln,
    "3001": _render_rail_ln,
    "3002": _render_rail_ln,
    "3004": _render_supply_bar,
    "3005": _render_supply_bar,
    "3007": _render_supply_bar,
    "3011": _render_supply_bar,
    "3012": render_transformer_psu,
    "3013": render_transformer_psu,
    "3014": render_transformer_psu,
    "5000": _render_1pole_power,
    "5001": _render_multipole_power,
    "5002": _render_multipole_power,
    "5003": _render_multipole_power,
    "5008": _render_multipole_power,
    "6000": render_breaker,
    "6001": render_breaker,
    "6002": render_breaker,
    "6003": render_breaker,
    "6006": render_breaker,
    "6007": _render_multipole_power,
    "6008": render_breaker,
    "6009": render_breaker,
    "6010": render_breaker,
    "6011": render_breaker,
    "6017": render_panel_breaker,
    "7000": _render_aux_contact,
    "7001": _render_aux_contact,
    "7004": _render_aux_contact,
    "7005": _render_aux_contact,
    "7006": _render_aux_contact,
    "7007": _render_aux_contact,
    "7008": _render_aux_contact,
    "7009": _render_aux_contact,
    "7018": render_contactor_panel,
    "7500": render_sensor,
    "7501": render_sensor,
    "7506": render_sensor,
    "7512": render_sensor,
    "7513": render_sensor,
    "7520": render_sensor,
    "7526": render_sensor,
    "7532": render_sensor,
    "7551": render_sensor,
    "7559": render_sensor,
    "8000": _render_pushbutton,
    "8001": _render_aux_contact,
    "8004": _render_pushbutton,
    "8005": _render_pushbutton,
    "8008": _render_pushbutton,
    "8009": _render_pushbutton,
    "8011": render_changeover,
    "8012": _render_pushbutton,
    "8013": _render_pushbutton,
    "8014": render_changeover,
    "8016": _render_aux_contact,
    "8017": _render_aux_contact,
    "8018": render_changeover,
    "8023": render_panel_button,
    "8100": render_control_block,
    "9000": _render_coil_box,
    "9003": _render_solenoid,
    "9004": _render_coil_box,
    "9005": _render_coil_box,
    "9008": _render_pilot_relay,
    "9009": _render_pilot_relay,
    "9013": _render_pilot_relay,
    "9041": render_phase_monitor,
}


def render_iec_component(ctx, comp) -> bool:
    """Render one IEC 60617 electromechanical component onto the sheet.

    Returns ``True`` when the code was handled here, ``False`` when the
    sheet renderer should fall back to its PLC / pneumatic / ladder / gate
    glyphs or the labeled bounding-box fallback.
    """
    handler = _HANDLERS.get(comp.type_code)
    if handler is None:
        return False
    handler(ctx, comp)
    return True


__all__ = ["MONO", "pin_names", "render_iec_component", "svg_contact", "svg_contact_v", "svg_pin", "svg_text"]
