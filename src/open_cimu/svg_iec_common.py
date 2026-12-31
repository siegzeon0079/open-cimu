"""Pure SVG primitives and shared rail glyphs for IEC components."""

from __future__ import annotations

from xml.sax.saxutils import escape as xml_escape

MONO = "ui-monospace, 'Cascadia Code', 'JetBrains Mono', Consolas, monospace"

_RAIL_LN = {"3000": ("L", "rail-l"), "3001": ("N", "rail-n"), "3002": ("PE", "rail-pe")}

_PLACEHOLDER_LABELS = ("", "-X")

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


def svg_contact(ctx, x0: float, y: float, x1: float, nc: bool, pin_gap: float = 4.0) -> None:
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


def svg_contact_v(ctx, x: float, y0: float, y1: float, nc: bool, pin_gap: float = 4.0) -> None:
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
        ctx.add(
            f'<line x1="{cx - 7:.1f}" y1="{base_y:.1f}" x2="{cx + 7:.1f}" y2="{base_y:.1f}" class="sym"/>'
        )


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


__all__ = ["MONO", "pin_names", "svg_contact", "svg_contact_v", "svg_pin", "svg_text"]
