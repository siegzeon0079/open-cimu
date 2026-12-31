"""Orchestrate full-sheet SVG rendering through presentation-only helpers."""

from __future__ import annotations

from xml.sax.saxutils import escape as xml_escape

from open_cimu.model import ProjectDossier
from open_cimu.render_svg_common import (
    _EMBED_NOTE,
    _STANDALONE_STYLE,
    _WIRE_ROLE_CLASS,
    HEADER_H,
    MARGIN,
    _net_classes,
    _plc_pin_labels,
    _SheetCtx,
    _u,
)
from open_cimu.render_svg_common import CYL_ROD_FRACTION as CYL_ROD_FRACTION  # noqa: PLC0414
from open_cimu.render_svg_common import SCALE as SCALE  # noqa: PLC0414
from open_cimu.render_svg_common import body_y1_label as body_y1_label  # noqa: PLC0414
from open_cimu.render_svg_components import _render_component
from open_cimu.svg_automation import (
    render_automation_component as render_automation_component,  # noqa: PLC0414
)
from open_cimu.svg_iec import MONO as MONO  # noqa: PLC0414
from open_cimu.svg_iec import render_iec_component as render_iec_component  # noqa: PLC0414
from open_cimu.svg_iec import svg_text as _text


def render_sheet_svg(dossier: ProjectDossier, embed: bool = False, title: str = "") -> str:
    """Render the full schematic sheet as a theme-aware SVG string."""
    ctx = _SheetCtx(dossier)
    title = title or dossier.sheet.titleblock.get("title", "") or dossier.source
    origin_x = ctx.view_min_x
    right_x = origin_x + ctx.w
    hdr_x = "0" if origin_x == 0.0 else f"{origin_x:.1f}"

    # 44px title banner: wrapped in <g class="svg-hdr"> so the inline dossier
    # can hide/crop it (the sheet-head strip already carries title + pills)
    # while standalone exports and PNG/SVG saves restore it from the group.
    ctx.add('<g class="svg-hdr">')
    ctx.add(
        f'<rect x="{hdr_x}" y="0" width="{ctx.w:.1f}" height="{HEADER_H:.1f}" class="hdr-band"/>'
    )
    _text(
        ctx,
        MARGIN,
        HEADER_H / 2 + 4,
        title,
        cls="hdr-title",
        size=13,
        anchor="start",
        weight=700,
    )
    ctx.add(
        f'<rect x="{right_x - 74:.1f}" y="{HEADER_H / 2 - 10:.1f}" width="58" height="20" rx="3" '
        f'class="hdr-pill"/>'
    )
    _text(ctx, right_x - 45, HEADER_H / 2 + 4, "CADe_SIMU", cls="hdr-pill-txt", size=10, weight=700)
    ctx.add(
        f'<line x1="{hdr_x}" y1="{HEADER_H:.1f}" x2="{right_x:.1f}" y2="{HEADER_H:.1f}" class="hdr-div"/>'
    )
    ctx.add("</g>")

    ctx.add(
        f'<rect x="{MARGIN:.1f}" y="{HEADER_H + MARGIN:.1f}" width="{_u(ctx.eff_w):.1f}" '
        f'height="{_u(ctx.eff_h):.1f}" class="sheet-frame"/>'
    )

    net_classes = _net_classes(dossier)
    plc_pins = _plc_pin_labels(dossier)
    for wire in dossier.wires:
        ax, ay = ctx.px(wire.x, wire.y)
        bx, by = ctx.px(wire.x2, wire.y2)
        if wire.is_junction:
            ctx.add(f'<circle cx="{ax:.1f}" cy="{ay:.1f}" r="3" class="junction"/>')
            continue
        cls = net_classes.get(wire.net_id) or _WIRE_ROLE_CLASS.get(wire.type_code, "wire")
        ctx.add(f'<line x1="{ax:.1f}" y1="{ay:.1f}" x2="{bx:.1f}" y2="{by:.1f}" class="{cls}"/>')

    for comp in dossier.components:
        _render_component(ctx, comp, plc_pins)

    style = _EMBED_NOTE if embed else _STANDALONE_STYLE
    body = "\n   ".join(ctx.body)
    vb_x = "0" if origin_x == 0.0 else f"{origin_x:.1f}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{ctx.w:.1f}" height="{ctx.h:.1f}" '
        f'viewBox="{vb_x} 0 {ctx.w:.1f} {ctx.h:.1f}" class="cimu-sheet-svg" role="img" '
        f'aria-label="{xml_escape(title)}">\n'
        f"  <style>{style}\n"
        "   .sym{stroke:var(--svg-sym);stroke-width:2;fill:none;stroke-linecap:round}\n"
        "   .pin-dot{fill:var(--svg-sym)}\n"
        "   .wire{stroke:var(--svg-wire);stroke-width:1.6;fill:none}\n"
        "   .wire-l{stroke:var(--rail-l);stroke-width:1.6;fill:none}\n"
        "   .wire-n{stroke:var(--rail-n);stroke-width:1.6;fill:none}\n"
        "   .wire-0v{stroke:var(--rail-0v);stroke-width:1.6;fill:none}\n"
        "   .wire-pe{stroke:var(--rail-pe);stroke-width:1.6;fill:none;stroke-dasharray:5 3}\n"
        "   .junction{fill:var(--svg-wire)}\n"
        "   .plc-pin{fill:var(--svg-box-hdr);stroke:var(--svg-box-stroke);stroke-width:1}\n"
        "   .rail-24v{stroke:var(--rail-24v);fill:var(--rail-24v);color:var(--rail-24v)}\n"
        "   .rail-0v{stroke:var(--rail-0v);fill:var(--rail-0v);color:var(--rail-0v)}\n"
        "   .rail-l{stroke:var(--rail-l);fill:var(--rail-l);color:var(--rail-l)}\n"
        "   .rail-n{stroke:var(--rail-n);fill:var(--rail-n);color:var(--rail-n)}\n"
        "   .rail-pe{stroke:var(--rail-pe);fill:var(--rail-pe);color:var(--rail-pe)}\n"
        "   .var-lbl{fill:var(--svg-var-lbl)}\n"
        "   .pin-lbl{fill:var(--svg-pin-lbl)}\n"
        "   .pin-lbl-stroke{stroke:var(--svg-pin-lbl);stroke-width:1.5}\n"
        "   .inst-lbl{fill:var(--svg-inst-lbl);font-weight:600}\n"
        "   .sym-accent{fill:var(--svg-sym-accent)}\n"
        "   .fn-box{stroke:var(--svg-box-stroke);stroke-width:1.5;fill:var(--svg-box)}\n"
        "   .fn-hdr{fill:var(--svg-box-hdr)}\n"
        "   .fn-stroke{stroke:var(--svg-box-stroke);stroke-width:1}\n"
        "   .fn-title{fill:var(--svg-var-lbl);font-weight:700}\n"
        "   .act{stroke:var(--svg-wire);stroke-width:1.2;stroke-dasharray:3 2}\n"
        "   .fallback{stroke:var(--svg-box-stroke);stroke-width:1.2;fill:var(--svg-box);"
        "stroke-dasharray:4 3}\n"
        "   .sheet-frame{fill:var(--svg-bg);stroke:var(--svg-box-stroke);stroke-width:1}\n"
        "   .hdr-band{fill:var(--svg-box-hdr)}\n"
        "   .hdr-div{stroke:var(--svg-box-stroke);stroke-width:1}\n"
        "   .hdr-title{fill:var(--svg-var-lbl)}\n"
        "   .hdr-pill{fill:#2563EB}\n"
        "   .hdr-pill-txt{fill:#FFFFFF}\n"
        f"  </style>\n  <g>\n   {body}\n  </g>\n</svg>\n"
    )


__all__ = ["render_sheet_svg"]
