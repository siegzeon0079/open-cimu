"""Pure SVG primitive helpers for supplemental IEC symbols."""

from __future__ import annotations

from xml.sax.saxutils import escape as xml_escape

_BREAKER_POLES = {
    "6000": 1,
    "6001": 2,
    "6002": 2,
    "6003": 3,
    "6006": 4,
    "6008": 2,
    "6009": 3,
    "6010": 1,
    "6011": 2,
}
_THERMAL_BREAKERS = frozenset({"6008", "6009", "6010", "6011"})
_SENSOR_3WIRE = frozenset({"7501", "7513"})

MONO = "ui-monospace, 'Cascadia Code', 'JetBrains Mono', Consolas, monospace"


def _text(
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


def _pin(ctx, x: float, y: float) -> None:
    ctx.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.8" class="pin-dot"/>')


def _pin_names(comp) -> list[str]:
    """Stripped terminal-name subfields of the type token."""
    return [p.strip() for p in comp.pin_labels]


def _contact_v(ctx, x: float, y0: float, y1: float, nc: bool, pin_gap: float = 4.0) -> None:
    """Vertical IEC 60617 NO/NC contact between (x, y0) and (x, y1)."""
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


def _span_y_bot(ctx, comp) -> float:
    """Bottom terminal row y: ``by + h`` units below the anchor (min 12)."""
    span = comp.by + comp.h
    if span < 8.0:
        span = 12.0
    return ctx.px(comp.x, comp.y + span)[1]
