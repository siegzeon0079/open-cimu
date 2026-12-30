"""Theme-aware full-sheet SVG schematic renderer (ISA-101 tokens, IEC 60617 glyphs).

Emits standalone-valid SVG (parses via ``xml.etree.ElementTree``) using the
canonical ``--svg-*`` CSS custom property palette from
``docs/design_guidelines.md`` with Light static fallbacks plus a
``prefers-color-scheme: dark`` block, or an embed variant that inherits the
tokens from the HTML dossier stylesheet.

This module owns the sheet context, viewBox/overflow framing, wires and
nets, PLC / pneumatic / ladder / gate glyphs, and ``<style>`` assembly; the
IEC 60617 electromechanical symbols live in the presentation-only
``svg_iec`` module and are dispatched via ``render_iec_component``.
"""

from __future__ import annotations

from xml.sax.saxutils import escape as xml_escape

from open_cimu.model import ProjectDossier
from open_cimu.svg_automation import render_automation_component
from open_cimu.svg_iec import MONO, render_iec_component
from open_cimu.svg_iec import svg_pin as _pin
from open_cimu.svg_iec import svg_text as _text

SCALE = 4.0  # drawing units -> px
MARGIN = 16.0
HEADER_H = 44.0
# ISO 1219-1 pneumatic cylinder: rod length as a fraction of the barrel width
CYL_ROD_FRACTION = 0.45

# Default placeholder labels that never render on power rails (they collide
# with adjacent component labels on real sheets)
_RAIL_PLACEHOLDER_LABELS = ("", "-X")

# `20000` simulation markers are pure 2D/3D placeholders: "XXX" (or empty)
# labels never render and never inflate the sheet overflow bounds (stray
# bottom-left XXX markers would otherwise grow the viewBox height).
_MARKER_PLACEHOLDER_LABELS = ("", "XXX")

_STANDALONE_STYLE = """
  :root { --svg-bg:#FFFFFF; --svg-box:#FFFFFF; --svg-box-hdr:#E2E8F0;
    --svg-box-stroke:#525D6B; --svg-rail:#1E242B; --svg-wire:#525D6B;
    --svg-sym:#1E242B; --svg-sym-accent:#2563EB; --svg-var-lbl:#1E242B;
    --svg-pin-lbl:#525D6B; --svg-inst-lbl:#525D6B; --svg-canvas:#ECEEF2;
    --rail-24v:#2563EB; --rail-0v:#525D6B; --rail-l:#D97706; --rail-n:#0369A1;
    --rail-pe:#059669; }
  @media (prefers-color-scheme: dark) {
    :root { --svg-bg:#2D3540; --svg-box:#252B33; --svg-box-hdr:#333C48;
      --svg-box-stroke:#98A2B3; --svg-rail:#CBD5E1; --svg-wire:#98A2B3;
      --svg-sym:#E2E6EC; --svg-sym-accent:#60A5FA; --svg-var-lbl:#E2E6EC;
      --svg-pin-lbl:#98A2B3; --svg-inst-lbl:#93C3FD; --svg-canvas:#1C2026;
      --rail-24v:#60A5FA; --rail-0v:#98A2B3; --rail-l:#F59E0B; --rail-n:#38BDF8;
      --rail-pe:#34D399; } }
"""

_EMBED_NOTE = "<!-- token palette inherited from dossier CSS (svg custom properties) -->"


def body_y1_label(body_y0: float, body_h: float) -> float:
    """Y position just below a cylinder body for the solenoid tag label."""
    return body_y0 + body_h + 12.0


def _u(v: float) -> float:
    """Drawing unit -> sheet-local px coordinate."""
    return v * SCALE


class _SheetCtx:
    """Sheet render context with auto-expanded effective geometry.

    ``eff_w``/``eff_h`` start at the declared sheet size and grow to cover
    any component box or wire endpoint that overflows the sheet — with a
    14-unit right pad (label breathing room) and a 6-unit bottom pad, each
    applied only on its own overflowing axis — so overflowing schematics
    are never cropped in ``Fit`` or ``100%`` mode. Content that fits keeps
    the exact declared geometry. Negative-x content that would fall left of
    the ``0``-origin viewBox expands ``viewBox`` ``min_x`` with a 6-unit
    left pad (again only when it actually clips, so fitting sheets stay
    byte-for-byte unchanged).
    """

    PAD_RIGHT = 14.0  # drawing units added right when content overflows width
    PAD_BOTTOM = 6.0  # drawing units added below when content overflows height
    PAD_LEFT = 6.0  # drawing units added left when negative x clips the viewBox

    def __init__(self, dossier: ProjectDossier) -> None:
        self.dossier = dossier
        sheet_w, sheet_h = dossier.sheet.width, dossier.sheet.height
        max_x, max_y = sheet_w, sheet_h
        min_x = 0.0
        for comp in dossier.components:
            if comp.type_code == "20000" and comp.label.strip() in _MARKER_PLACEHOLDER_LABELS:
                # placeholder XXX/empty simulation markers never inflate the
                # overflow bounds (nothing is drawn for them either)
                continue
            x0, y0, x1, y1 = comp.box()
            max_x = max(max_x, comp.x, x0, x1)
            max_y = max(max_y, comp.y, y0, y1)
            min_x = min(min_x, comp.x, x0, x1)
            if comp.type_code == "4002":
                max_x = max(max_x, comp.x2)
                max_y = max(max_y, comp.y2)
                min_x = min(min_x, comp.x2)
            if comp.type_code in ("10500", "10501"):
                # ISO 1219-1 cylinder: the piston rod tip exits the right
                # end-cap and must never be clipped by the sheet frame.
                left = comp.x + (comp.bx if comp.bx < 0 else 0.0)
                rod_tip = left + (abs(comp.w) or 15.0) * (1.0 + CYL_ROD_FRACTION)
                max_x = max(max_x, rod_tip)
                min_x = min(min_x, left)
        for w in dossier.wires:
            max_x = max(max_x, w.x, w.x2)
            max_y = max(max_y, w.y, w.y2)
            min_x = min(min_x, w.x, w.x2)
        self.eff_w = max_x + (self.PAD_RIGHT if max_x > sheet_w else 0.0)
        self.eff_h = max_y + (self.PAD_BOTTOM if max_y > sheet_h else 0.0)
        left_px = MARGIN + _u(min_x)
        self.view_min_x = left_px - _u(self.PAD_LEFT) if left_px < 0.0 else 0.0
        self.w = _u(self.eff_w) + 2 * MARGIN - self.view_min_x
        self.h = HEADER_H + _u(self.eff_h) + 2 * MARGIN
        self.body: list[str] = []

    def px(self, x: float, y: float) -> tuple[float, float]:
        return MARGIN + _u(x), HEADER_H + MARGIN + _u(y)

    def add(self, s: str) -> None:
        self.body.append(s)


def _contact(
    ctx: _SheetCtx, x0: float, y: float, x1: float, nc: bool, pin_gap: float = 4.0
) -> None:
    """Ladder-rung NO/NC contact between (x0, y) and (x1, y)."""
    mid = (x0 + x1) / 2.0
    ctx.add(f'<line x1="{x0:.1f}" y1="{y:.1f}" x2="{mid - pin_gap:.1f}" y2="{y:.1f}" class="sym"/>')
    ctx.add(f'<line x1="{mid + pin_gap:.1f}" y1="{y:.1f}" x2="{x1:.1f}" y2="{y:.1f}" class="sym"/>')
    # Two slanted movable/fixed contact bars (NO break symbol)
    ctx.add(
        f'<line x1="{mid - pin_gap:.1f}" y1="{y - 6:.1f}" x2="{mid:.1f}" y2="{y + 6:.1f}" class="sym"/>'
    )
    ctx.add(
        f'<line x1="{mid:.1f}" y1="{y - 6:.1f}" x2="{mid + pin_gap:.1f}" y2="{y + 6:.1f}" class="sym"/>'
    )
    if nc:
        span = 10.0
        cx = mid + 3.0
        ctx.add(
            f'<line x1="{cx - span:.1f}" y1="{y - 4:.1f}" x2="{cx + span:.1f}" y2="{y - 4:.1f}" class="sym"/>'
        )


def _coil(ctx: _SheetCtx, x0: float, y: float, x1: float, modifier: str = "") -> None:
    """Ladder-rung coil as two curved path arcs, flush to outer arc midpoints."""
    mid = (x0 + x1) / 2.0
    r = min(9.0, (x1 - x0) / 4.0 - 2.0)
    r = max(1.0, r)
    ctx.add(
        f'<path d="M {mid - r:.1f} {y - r:.1f} A {r:.1f} {r:.1f} 0 0 0 '
        f'{mid - r:.1f} {y + r:.1f}" class="sym" fill="none"/>'
    )
    ctx.add(
        f'<path d="M {mid + r:.1f} {y - r:.1f} A {r:.1f} {r:.1f} 0 0 1 '
        f'{mid + r:.1f} {y + r:.1f}" class="sym" fill="none"/>'
    )
    ctx.add(f'<line x1="{x0:.1f}" y1="{y:.1f}" x2="{mid - r:.1f}" y2="{y:.1f}" class="sym"/>')
    ctx.add(f'<line x1="{mid + r:.1f}" y1="{y:.1f}" x2="{x1:.1f}" y2="{y:.1f}" class="sym"/>')
    if modifier:
        _text(ctx, mid, y + 3.5, modifier, cls="sym-accent", size=12, weight=700)


def _fn_box(
    ctx: _SheetCtx,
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


_RAIL_CLASS = {
    "3008": "rail-24v",
    "3009": "rail-0v",
    "3003": "rail-l",
    "3010": "rail-24v",
}
_RAIL_TEXT = {
    "3008": "+24V",
    "3009": "0V",
    "3003": "L/N",
    "3010": "+/-",
}
# Rail pin names (net naming) -> wire color class
_RAIL_PIN_CLASS = {
    "+24V": "rail-24v",
    "0V": "rail-0v",
    "L": "rail-l",
    "N": "rail-n",
    "+": "rail-24v",
    "-": "rail-0v",
    "PE": "rail-pe",
}
# Wire AC/DC/PE role classes (applied when the net has no named rail)
_WIRE_ROLE_CLASS = {
    "4000": "wire-l",
    "4009": "wire-n",
    "4010": "wire-pe",
    "4019": "wire-0v",
}


def _net_classes(dossier: ProjectDossier) -> dict[int, str]:
    """Map wire net_id -> CSS class (named rail nets first, then wire AC/DC role)."""
    classes: dict[int, str] = {}
    for net in dossier.nets:
        cls = ""
        for pin in net.pins:
            if pin.get("family") == "rail":
                cls = _RAIL_PIN_CLASS.get(str(pin.get("pin", "")), "")
                if cls:
                    break
        if cls:
            for did in [net.net_id, *net.declared_ids]:
                if did:
                    classes[did] = cls
    return classes


def _plc_pin_labels(dossier: ProjectDossier) -> dict[int, list[tuple[float, float, str]]]:
    """Touched PLC terminal pins per record idx: {idx: [(x, y, pin_name), ...]}."""
    out: dict[int, list[tuple[float, float, str]]] = {}
    for net in dossier.nets:
        for pin in net.pins:
            if pin.get("family") == "plc":
                point = pin.get("point")
                if point:
                    out.setdefault(int(pin["idx"]), []).append(
                        (float(point[0]), float(point[1]), str(pin.get("pin", "")))
                    )
    return out


def _plc_terminal_text(ctx, tx: float, ty: float, top: bool, name: str) -> None:
    """Rotated (-90) PLC terminal label anchored inside the top/bottom edge.

    Vertical labels never collide horizontally on 6-unit-spaced terminal
    banks (I0.0..I1.5, Q0.0..Q1.1, L1/N/PE/L+/M/1M).
    """
    txt = xml_escape(name.strip())
    if not txt:
        return
    ay = ty + 18.0 if top else ty - 12.0
    ctx.add(
        f'<text x="{tx:.1f}" y="{ay:.1f}" class="pin-lbl" font-size="9.5" '
        f'font-family="{MONO}" text-anchor="middle" font-weight="500" '
        f'transform="rotate(-90 {tx:.1f} {ay:.1f})">{txt}</text>'
    )


def _render_component(ctx: _SheetCtx, comp, plc_pins: dict[int, list] | None = None) -> None:
    # IEC 60617 electromechanical glyphs first; automation-domain glyphs
    # (ladder timers/counters, drives, GRAFCET, extra PLC blocks) second;
    # everything below is the sheet renderer's own territory (rails, ladder,
    # PLC, gates, cylinders).
    if render_iec_component(ctx, comp):
        return
    if render_automation_component(ctx, comp):
        return

    code = comp.type_code
    px, py = ctx.px(comp.x, comp.y)
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    right_pin = ctx.px(comp.x + comp.bx + comp.w, comp.y)

    if code in _RAIL_TEXT:
        # Power rails: 1-pin (3008/3009) or 2-pin (3003 L/N, 3010 +/-)
        two_pin = code in ("3003", "3010")
        pin2 = ctx.px(comp.x + 6, comp.y)
        ctx.add(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2.6" class="{_RAIL_CLASS[code]}" fill="currentColor"/>')
        if two_pin:
            ctx.add(
                f'<circle cx="{pin2[0]:.1f}" cy="{py:.1f}" r="2.6" class="{_RAIL_CLASS[code]}" fill="currentColor"/>'
            )
            _text(ctx, px - 4, py + 4, _RAIL_TEXT[code][0], cls=_RAIL_CLASS[code], size=11.5, anchor="end")
            _text(ctx, pin2[0] + 4, py + 4, _RAIL_TEXT[code][-1], cls=_RAIL_CLASS[code], size=11.5, anchor="start")
        else:
            _text(ctx, px - 4, py + 4, _RAIL_TEXT[code], cls=_RAIL_CLASS[code], size=11.5, anchor="end")
        if comp.label.strip() not in _RAIL_PLACEHOLDER_LABELS:
            _text(ctx, px + (pin2[0] - px if two_pin else 24.0), py - 6, comp.label, cls="var-lbl", size=11.5)
        return

    if code in ("10050", "10051"):
        _contact(ctx, px, py, right_pin[0], nc=code == "10051")
        _pin(ctx, px, py)
        _pin(ctx, right_pin[0], py)
        _text(ctx, (px + right_pin[0]) / 2.0, py - 10, comp.label, cls="var-lbl")
        return

    if code in ("10060", "10061", "10062"):
        mod = {"10060": "", "10061": "S", "10062": "R"}[code]
        _coil(ctx, px, py, right_pin[0], modifier=mod)
        _pin(ctx, px, py)
        _pin(ctx, right_pin[0], py)
        _text(ctx, (px + right_pin[0]) / 2.0, py - 14, comp.label, cls="var-lbl")
        return

    if code == "10066":
        _fn_box(ctx, bx0, by0, bx1, by1, "TON")
        params = comp.params or {}
        time_base = params.get("time_base", "")
        preset = params.get("preset", "")
        # Exact TON pins: IN=(0,0), Q=(15,6)
        q_pin = ctx.px(comp.x + 15, comp.y + 6)
        ctx.add(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{bx0:.1f}" y2="{py:.1f}" class="sym"/>')
        ctx.add(f'<line x1="{bx1:.1f}" y1="{q_pin[1]:.1f}" x2="{q_pin[0]:.1f}" y2="{q_pin[1]:.1f}" class="sym"/>')
        _text(ctx, px - 4, py + 3, "IN", cls="pin-lbl", size=10.5, anchor="end", weight=500)
        _text(ctx, q_pin[0] + 4, q_pin[1] + 3, "Q", cls="pin-lbl", size=10.5, anchor="start", weight=500)
        pt = f"PT={preset}" if preset else "PT=?"
        tb = f" TB={time_base}" if time_base else ""
        _text(ctx, (bx0 + bx1) / 2.0, by1 - 4, pt + tb, cls="pin-lbl", size=10.5, weight=500)
        _text(ctx, (bx0 + bx1) / 2.0, by0 - 5, comp.label, cls="inst-lbl", size=10.5)
        _pin(ctx, px, py)
        _pin(ctx, q_pin[0], q_pin[1])
        return

    if code in ("10000", "10010"):
        title = "&" if code == "10000" else ">=1"
        _fn_box(ctx, bx0, by0, bx1, by1, title)
        # Exact gate pins: IN1=(0,0), IN2=(0,6), OUT=(15,6)
        in2 = ctx.px(comp.x, comp.y + 6)
        out = ctx.px(comp.x + 15, comp.y + 6)
        ctx.add(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{bx0:.1f}" y2="{py:.1f}" class="sym"/>')
        ctx.add(f'<line x1="{in2[0]:.1f}" y1="{in2[1]:.1f}" x2="{bx0:.1f}" y2="{in2[1]:.1f}" class="sym"/>')
        ctx.add(f'<line x1="{bx1:.1f}" y1="{out[1]:.1f}" x2="{out[0]:.1f}" y2="{out[1]:.1f}" class="sym"/>')
        _text(ctx, px - 4, py + 3, "IN1", cls="pin-lbl", size=10.5, anchor="end", weight=500)
        _text(ctx, in2[0] - 4, in2[1] + 3, "IN2", cls="pin-lbl", size=10.5, anchor="end", weight=500)
        _text(ctx, out[0] + 4, out[1] + 3, "OUT", cls="pin-lbl", size=10.5, anchor="start", weight=500)
        _text(ctx, (bx0 + bx1) / 2.0, by0 - 5, comp.label, cls="inst-lbl", size=10.5)
        _pin(ctx, px, py)
        _pin(ctx, in2[0], in2[1])
        _pin(ctx, out[0], out[1])
        return

    if code in ("10202", "10203"):
        title = "LOGO!" if code == "10202" else "S7-1200"
        _fn_box(ctx, bx0, by0, bx1, by1, title, hdr_h=14.0)
        # Module label + IP address centered in the body, well clear of the
        # rotated terminal label zones along the top/bottom inner edges.
        mid_x, mid_y = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0
        _text(ctx, mid_x, mid_y - 8, comp.label, cls="var-lbl", size=10.5)
        if comp.tail_extra:
            _text(ctx, mid_x, mid_y + 8, comp.tail_extra, cls="pin-lbl", size=9.5, weight=500)
        # Named terminal ticks + rotated labels for every wired PLC pin
        # (exact terminal maps); -90 labels sit inside the top/bottom edges
        # so 6-unit-spaced terminals never collide horizontally.
        for wx, wy, pname in (plc_pins or {}).get(comp.idx, []):
            tx, ty = ctx.px(wx, wy)
            ctx.add(f'<rect x="{tx - 3:.1f}" y="{ty - 3:.1f}" width="6" height="6" rx="0" class="plc-pin"/>')
            top = ty < mid_y
            _plc_terminal_text(ctx, tx, ty, top, pname)
        return

    if code in ("10500", "10501"):
        body_x0 = px + _u(comp.bx) if comp.bx < 0 else px
        body_y0 = py + _u(comp.by) if comp.by < 0 else py
        body_w = _u(abs(comp.w)) or 60.0
        body_h = _u(abs(comp.h)) or 24.0
        ctx.add(
            f'<rect x="{body_x0:.1f}" y="{body_y0:.1f}" '
            f'width="{body_w:.1f}" height="{body_h:.1f}" rx="0" class="sym" fill="none"/>'
        )
        body_x1 = body_x0 + body_w
        body_y1 = body_y0 + body_h
        body_ymid = body_y0 + body_h / 2.0
        # ISO 1219-1 cylinder: piston head (vertical bar inside the barrel)
        # with the rod shaft exiting through the right end-cap
        piston_x = body_x0 + body_w * 0.55
        ctx.add(
            f'<line x1="{piston_x:.1f}" y1="{body_y0 + 2:.1f}" x2="{piston_x:.1f}" '
            f'y2="{body_y1 - 2:.1f}" class="sym"/>'
        )
        rod_len = body_w * CYL_ROD_FRACTION
        ctx.add(
            f'<line x1="{piston_x:.1f}" y1="{body_ymid:.1f}" x2="{body_x1 + rod_len:.1f}" '
            f'y2="{body_ymid:.1f}" class="sym"/>'
        )
        params = comp.params or {}
        ext = params.get("extend_solenoid", "")
        ret = params.get("retract_solenoid", "")
        if ext or ret:
            tag = "/".join(p for p in (ext, ret) if p)
            _text(ctx, (body_x0 + body_x1) / 2.0, body_y1_label(body_y0, body_h), tag, cls="pin-lbl", size=9.5, weight=500)
        _text(ctx, (body_x0 + body_x1) / 2.0, body_y0 - 5, comp.label, cls="var-lbl")
        return

    # Graceful fallback: clean labeled bounding box
    ctx.add(
        f'<rect x="{bx0:.1f}" y="{by0:.1f}" width="{bx1 - bx0:.1f}" height="{by1 - by0:.1f}" '
        f'rx="2" class="fallback"/>'
    )
    _text(ctx, (bx0 + bx1) / 2.0, (by0 + by1) / 2.0 - 2, comp.label or f"REC {comp.rec_id}", cls="var-lbl")
    _text(ctx, (bx0 + bx1) / 2.0, (by0 + by1) / 2.0 + 10, f"#{code}", cls="pin-lbl", size=9.5, weight=500)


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
    ctx.add(f'<rect x="{hdr_x}" y="0" width="{ctx.w:.1f}" height="{HEADER_H:.1f}" class="hdr-band"/>')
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
    ctx.add(f'<line x1="{hdr_x}" y1="{HEADER_H:.1f}" x2="{right_x:.1f}" y2="{HEADER_H:.1f}" class="hdr-div"/>')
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
