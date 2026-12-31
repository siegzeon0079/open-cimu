"""Theme and SVG primitives shared by the LAD and FBD renderers."""

from __future__ import annotations

import html

MIN_LAD_WIDTH = 760

WIDE_SVG_THRESHOLD = 1600

HEADER_HEIGHT = 44


def _palette(theme: str) -> dict[str, str]:
    if theme == "dark":
        return {
            "bg": "var(--svg-bg, #1C2026)",
            "hdr_bg": "var(--logic-hdr-bg, #252B33)",
            "hdr_line": "var(--logic-hdr-line, #38414D)",
            "ink": "var(--ink-primary, #E2E6EC)",
            "wire": "var(--svg-wire, #98A2B3)",
            "rail": "var(--svg-rail, #CBD5E1)",
            "box_fill": "var(--svg-box, #252B33)",
            "box_hdr": "var(--svg-box-hdr, #333C48)",
            "box_stroke": "var(--svg-box-stroke, #98A2B3)",
            "accent": "var(--svg-sym-accent, #60A5FA)",
            "pin": "var(--svg-pin-lbl, #98A2B3)",
        }
    return {
        "bg": "var(--svg-bg, #FFFFFF)",
        "hdr_bg": "var(--logic-hdr-bg, #E8EDF3)",
        "hdr_line": "var(--logic-hdr-line, #CBD5E1)",
        "ink": "var(--ink-primary, #1E242B)",
        "wire": "var(--svg-wire, #525D6B)",
        "rail": "var(--svg-rail, #1E242B)",
        "box_fill": "var(--svg-box, #FFFFFF)",
        "box_hdr": "var(--svg-box-hdr, #E2E8F0)",
        "box_stroke": "var(--svg-box-stroke, #525D6B)",
        "accent": "var(--svg-sym-accent, #2563EB)",
        "pin": "var(--svg-pin-lbl, #525D6B)",
    }


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _line(x1: float, y1: float, x2: float, y2: float, stroke: str, width: float = 1.5) -> str:
    return (
        f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
        f'stroke="{stroke}" stroke-width="{width:g}"/>'
    )


def _text(
    x: float,
    y: float,
    content: str,
    fill: str,
    size: int = 11,
    anchor: str = "middle",
    weight: str = "400",
    mono: bool = True,
) -> str:
    family = (
        "ui-monospace,&quot;Cascadia Code&quot;,Consolas,monospace"
        if mono
        else "system-ui,-apple-system,&quot;Segoe UI&quot;,Arial,sans-serif"
    )
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" fill="{fill}" font-size="{size}" '
        f'font-weight="{weight}" text-anchor="{anchor}" '
        f'font-family="{family}">{_esc(content)}</text>'
    )


def _header_svg(
    width: float, rung_index: int, coil_label: str, mode: str, pal: dict[str, str]
) -> list[str]:
    title = f"Rung {rung_index} \u2014 {coil_label or '?'}"
    pill_w = 46
    pill_h = 22
    pill_x = width - 16 - pill_w
    pill_y = (HEADER_HEIGHT - pill_h) / 2
    return [
        f'<rect x="0" y="0" width="{width:.1f}" height="{HEADER_HEIGHT}" fill="{pal["hdr_bg"]}"/>',
        _line(0, HEADER_HEIGHT, width, HEADER_HEIGHT, pal["hdr_line"], 1),
        _text(16, 27, title, pal["ink"], size=13, anchor="start", weight="700", mono=False),
        f'<rect x="{pill_x:.1f}" y="{pill_y:.1f}" width="{pill_w}" height="{pill_h}" rx="4" fill="#2563EB"/>',
        _text(
            pill_x + pill_w / 2,
            pill_y + 15,
            mode.upper(),
            "#FFFFFF",
            size=11,
            anchor="middle",
            weight="700",
            mono=False,
        ),
    ]


def _wrap_svg(width: float, height: float, cls: str, pal: dict[str, str], body: list[str]) -> str:
    w = round(width)
    h = round(height)
    classes = cls + (" wide-svg" if w > WIDE_SVG_THRESHOLD else "")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" class="{classes}" '
        f'width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="{pal["bg"]}"/>'
        + "".join(body)
        + "</svg>"
    )
