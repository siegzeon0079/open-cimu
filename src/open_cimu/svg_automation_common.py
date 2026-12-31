"""Pure SVG primitives shared by automation glyph families."""

from __future__ import annotations

from xml.sax.saxutils import escape as xml_escape

MONO = "ui-monospace, 'Cascadia Code', 'JetBrains Mono', Consolas, monospace"

_MACHINE_KIND = {
    "1003": ("M", "3~"),
    "1004": ("M", "3~"),
    "1006": ("M", "="),
    "1007": ("M", "="),
    "1053": ("G", "3~"),
    "1054": ("G", "~"),
    "1055": ("G", "3~"),
    "1057": ("G", "="),
    "1058": ("G", "="),
}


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


def _text_v(
    ctx,
    x: float,
    y: float,
    content: str,
    cls: str = "var-lbl",
    size: float = 11.5,
    weight: int = 600,
) -> None:
    """Vertical (bottom-to-top) text, rotated -90 degrees about its anchor."""
    txt = xml_escape(content.strip())
    if not txt:
        return
    ctx.add(
        f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" font-size="{size}" '
        f'font-family="{MONO}" text-anchor="middle" font-weight="{weight}" '
        f'transform="rotate(-90 {x:.1f} {y:.1f})">{txt}</text>'
    )


def _pin(ctx, x: float, y: float) -> None:
    ctx.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.8" class="pin-dot"/>')


def _fn_box(
    ctx,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    title: str,
    hdr_h: float = 12.0,
) -> None:
    ctx.add(
        f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" '
        f'rx="0" class="fn-box"/>'
    )
    ctx.add(
        f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{hdr_h:.1f}" '
        f'rx="0" class="fn-hdr"/>'
    )
    _text(ctx, (x0 + x1) / 2.0, y0 + hdr_h - 3.0, title, cls="fn-title", size=11.5, weight=700)
    ctx.add(
        f'<line x1="{x0:.1f}" y1="{y0 + hdr_h:.1f}" x2="{x1:.1f}" y2="{y0 + hdr_h:.1f}" '
        f'class="fn-stroke"/>'
    )


def _sym_rect(ctx, x0: float, y0: float, x1: float, y1: float) -> None:
    ctx.add(
        f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" '
        f'rx="0" class="sym"/>'
    )


def _pin_names(comp) -> list[str]:
    """Stripped terminal-name subfields of the type token (slot 2 onwards)."""
    return [p.strip() for p in comp.pin_labels if p.strip()]
