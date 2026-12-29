"""Theme-aware full-sheet SVG schematic renderer (ISA-101 tokens, IEC 60617 glyphs).

Emits standalone-valid SVG (parses via ``xml.etree.ElementTree``) using the
canonical ``--svg-*`` CSS custom property palette from
``docs/design_guidelines.md`` with Light static fallbacks plus a
``prefers-color-scheme: dark`` block, or an embed variant that inherits the
tokens from the HTML dossier stylesheet.
"""

from __future__ import annotations

from xml.sax.saxutils import escape as xml_escape

from open_cimu.model import ProjectDossier

SCALE = 4.0  # drawing units -> px
MARGIN = 16.0
HEADER_H = 44.0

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

MONO = "ui-monospace, 'Cascadia Code', 'JetBrains Mono', Consolas, monospace"


def body_y1_label(body_y0: float, body_h: float) -> float:
    """Y position just below a cylinder body for the solenoid tag label."""
    return body_y0 + body_h + 12.0


def _u(v: float) -> float:
    """Drawing unit -> sheet-local px coordinate."""
    return v * SCALE


class _SheetCtx:
    """Sheet render context with auto-expanded effective geometry.

    ``eff_w``/``eff_h`` start at the declared sheet size and grow to cover any
    component box or wire endpoint that overflows the sheet (plus a 6-unit
    right/bottom pad), so overflowing schematics are never cropped in ``Fit``
    or ``100%`` mode. Content that fits keeps the exact declared geometry.
    """

    PAD = 6.0  # drawing units added right/below only when content overflows

    def __init__(self, dossier: ProjectDossier) -> None:
        self.dossier = dossier
        sheet_w, sheet_h = dossier.sheet.width, dossier.sheet.height
        max_x, max_y = sheet_w, sheet_h
        for comp in dossier.components:
            x0, y0, x1, y1 = comp.box()
            max_x = max(max_x, comp.x, x0, x1)
            max_y = max(max_y, comp.y, y0, y1)
        for w in dossier.wires:
            max_x = max(max_x, w.x, w.x2)
            max_y = max(max_y, w.y, w.y2)
        self.eff_w = max_x + (self.PAD if max_x > sheet_w else 0.0)
        self.eff_h = max_y + (self.PAD if max_y > sheet_h else 0.0)
        self.w = _u(self.eff_w) + 2 * MARGIN
        self.h = HEADER_H + _u(self.eff_h) + 2 * MARGIN
        self.body: list[str] = []

    def px(self, x: float, y: float) -> tuple[float, float]:
        return MARGIN + _u(x), HEADER_H + MARGIN + _u(y)

    def add(self, s: str) -> None:
        self.body.append(s)


def _text(
    ctx: _SheetCtx,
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


def _pin(ctx: _SheetCtx, x: float, y: float) -> None:
    ctx.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.8" class="pin-dot"/>')


def _contact(
    ctx: _SheetCtx, x0: float, y: float, x1: float, nc: bool, pin_gap: float = 4.0
) -> None:
    """IEC 60617 NO/NC contact between (x0, y) and (x1, y)."""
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
    """IEC 60617 coil as two curved path arcs, flush to outer arc midpoints."""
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


def _contact_v(
    ctx: _SheetCtx, x: float, y0: float, y1: float, nc: bool, pin_gap: float = 4.0
) -> None:
    """Vertical IEC 60617 NO/NC contact between (x, y0) and (x, y1)."""
    mid = (y0 + y1) / 2.0
    ctx.add(f'<line x1="{x:.1f}" y1="{y0:.1f}" x2="{x:.1f}" y2="{mid - pin_gap:.1f}" class="sym"/>')
    ctx.add(f'<line x1="{x:.1f}" y1="{mid + pin_gap:.1f}" x2="{x:.1f}" y2="{y1:.1f}" class="sym"/>')
    ctx.add(
        f'<line x1="{x - 6:.1f}" y1="{mid - pin_gap:.1f}" x2="{x + 6:.1f}" y2="{mid:.1f}" class="sym"/>'
    )
    ctx.add(
        f'<line x1="{x - 6:.1f}" y1="{mid + pin_gap:.1f}" x2="{x + 6:.1f}" y2="{mid:.1f}" class="sym"/>'
    )
    if nc:
        span = 10.0
        ctx.add(
            f'<line x1="{x - 4:.1f}" y1="{mid - span:.1f}" x2="{x - 4:.1f}" y2="{mid + span:.1f}" class="sym"/>'
        )


def _actuator_pushbutton_v(ctx: _SheetCtx, x: float, mid: float) -> None:
    ctx.add(
        f'<rect x="{x - 15:.1f}" y="{mid - 3:.1f}" width="8" height="6" rx="1" class="sym" fill="none"/>'
    )
    ctx.add(
        f'<line x1="{x - 11:.1f}" y1="{mid:.1f}" x2="{x - 4:.1f}" y2="{mid:.1f}" class="act"/>'
    )
    ctx.add(
        f'<line x1="{x - 19:.1f}" y1="{mid - 5:.1f}" x2="{x - 19:.1f}" y2="{mid + 5:.1f}" class="sym"/>'
    )


def _actuator_roller_v(ctx: _SheetCtx, x: float, mid: float) -> None:
    ctx.add(f'<line x1="{x - 11:.1f}" y1="{mid:.1f}" x2="{x - 4:.1f}" y2="{mid:.1f}" class="act"/>')
    ctx.add(f'<circle cx="{x - 15:.1f}" cy="{mid:.1f}" r="3.5" class="sym" fill="none"/>')


def _timer_arc(ctx: _SheetCtx, cx: float, base_y: float, off_delay: bool) -> None:
    """IEC timer-contact marker: umbrella arc over the movable bars.

    On-delay contacts carry the open arc; off-delay contacts close the arc
    with a base chord (filled-umbrella look).
    """
    ctx.add(
        f'<path d="M {cx - 7:.1f} {base_y:.1f} A 7 7 0 0 1 {cx + 7:.1f} '
        f'{base_y:.1f}" class="sym" fill="none"/>'
    )
    if off_delay:
        ctx.add(f'<line x1="{cx - 7:.1f}" y1="{base_y:.1f}" x2="{cx + 7:.1f}" y2="{base_y:.1f}" class="sym"/>')


def _pinlbls(comp) -> list[str]:
    """Stripped terminal-name subfields of the type token (slot 2 onwards)."""
    return [p.strip() for p in comp.pin_labels]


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
    "3000": "rail-l",
    "3001": "rail-n",
    "3003": "rail-l",
    "3010": "rail-24v",
}
_RAIL_TEXT = {
    "3008": "+24V",
    "3009": "0V",
    "3000": "L",
    "3001": "N",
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


def _render_component(ctx: _SheetCtx, comp, plc_pins: dict[int, list] | None = None) -> None:
    code = comp.type_code
    px, py = ctx.px(comp.x, comp.y)
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    right_pin = ctx.px(comp.x + comp.bx + comp.w, comp.y)

    if code in _RAIL_TEXT:
        # Power rails: 1-pin (3000/3001/3008/3009) or 2-pin (3003 L/N, 3010 +/-)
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
        if comp.label:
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

    if code in ("8000", "8004", "8008"):
        y_bot = ctx.px(comp.x, comp.y + comp.by + comp.h)[1]
        mid = (py + y_bot) / 2.0
        _contact_v(ctx, px, py, y_bot, nc=code == "8004")
        _actuator_pushbutton_v(ctx, px, mid)
        _pin(ctx, px, py)
        _pin(ctx, px, y_bot)
        _text(ctx, px + 5, mid + 4, comp.label, cls="var-lbl", anchor="start")
        return

    if code == "8012":
        y_bot = ctx.px(comp.x, comp.y + comp.by + comp.h)[1]
        mid = (py + y_bot) / 2.0
        _contact_v(ctx, px, py, y_bot, nc=False)
        _actuator_roller_v(ctx, px, mid)
        _pin(ctx, px, py)
        _pin(ctx, px, y_bot)
        _text(ctx, px + 5, mid + 4, comp.label, cls="var-lbl", anchor="start")
        return

    if code == "9003":
        y_bot = ctx.px(comp.x, comp.y + comp.by + comp.h)[1]
        mid = (py + y_bot) / 2.0
        ctx.add(
            f'<rect x="{px - 7:.1f}" y="{mid - 7:.1f}" width="14" height="14" rx="1.5" '
            f'class="sym" fill="none"/>'
        )
        ctx.add(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{px:.1f}" y2="{mid - 7:.1f}" class="sym"/>')
        ctx.add(f'<line x1="{px:.1f}" y1="{mid + 7:.1f}" x2="{px:.1f}" y2="{y_bot:.1f}" class="sym"/>')
        _pin(ctx, px, py)
        _pin(ctx, px, y_bot)
        _text(ctx, px + 10, mid + 4, comp.label, cls="var-lbl", anchor="start")
        return

    if code == "9008":
        y_bot = ctx.px(comp.x, comp.y + comp.by + comp.h)[1]
        mid = (py + y_bot) / 2.0
        r = 7.0
        ctx.add(f'<circle cx="{px:.1f}" cy="{mid:.1f}" r="{r}" class="sym" fill="none"/>')
        k = r * 0.7071
        ctx.add(f'<line x1="{px - k:.1f}" y1="{mid - k:.1f}" x2="{px + k:.1f}" y2="{mid + k:.1f}" class="sym"/>')
        ctx.add(f'<line x1="{px - k:.1f}" y1="{mid + k:.1f}" x2="{px + k:.1f}" y2="{mid - k:.1f}" class="sym"/>')
        ctx.add(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{px:.1f}" y2="{mid - r:.1f}" class="sym"/>')
        ctx.add(f'<line x1="{px:.1f}" y1="{mid + r:.1f}" x2="{px:.1f}" y2="{y_bot:.1f}" class="sym"/>')
        _pin(ctx, px, py)
        _pin(ctx, px, y_bot)
        _text(ctx, px + 12, mid + 4, comp.label, cls="var-lbl", anchor="start")
        return

    if code == "1002":
        cx, cy, r = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0, min(bx1 - bx0, by1 - by0) / 2.0
        ctx.add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" class="sym" fill="none"/>')
        _text(ctx, cx, cy + 2, "M", cls="var-lbl", size=13, weight=700)
        _text(ctx, cx, cy + r / 2.0 + 6, "~", cls="pin-lbl", size=10, weight=500)
        _text(ctx, cx, by1 + 12, comp.label, cls="var-lbl")
        # Exact motor pins: U1=(0,0), V1=(12,0)
        v_pin = ctx.px(comp.x + 12, comp.y)
        _pin(ctx, px, py)
        _pin(ctx, v_pin[0], py)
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
        _text(ctx, (bx0 + bx1) / 2.0, by1 - 5, comp.label, cls="var-lbl", size=10.5)
        if comp.tail_extra:
            _text(ctx, (bx0 + bx1) / 2.0, by1 + 11, comp.tail_extra, cls="pin-lbl", size=9.5, weight=500)
        # Named terminal ticks for every wired PLC pin (exact terminal maps)
        for wx, wy, pname in (plc_pins or {}).get(comp.rec_id, []):
            tx, ty = ctx.px(wx, wy)
            ctx.add(f'<rect x="{tx - 3:.1f}" y="{ty - 3:.1f}" width="6" height="6" rx="0" class="plc-pin"/>')
            above = ty - 6.0 < by0 or (by0 <= ty <= by1 and ty < (by0 + by1) / 2.0)
            _text(
                ctx, tx, ty - 5.0 if above else ty + 12.0, pname,
                cls="pin-lbl", size=9.5, weight=500,
            )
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
        body_ymid = body_y0 + body_h / 2.0
        # Piston + rod (rod extends from the body; (x2, y2) is stale drag residue)
        rod_len = body_w * 0.45
        ctx.add(
            f'<line x1="{body_x1:.1f}" y1="{body_ymid:.1f}" x2="{body_x1 + rod_len:.1f}" '
            f'y2="{body_ymid:.1f}" class="sym"/>'
        )
        rod_x = body_x1 + rod_len * 0.55
        ctx.add(
            f'<rect x="{rod_x:.1f}" y="{body_ymid - 4:.1f}" width="{rod_len * 0.45:.1f}" '
            f'height="8" rx="0" class="sym" fill="none"/>'
        )
        params = comp.params or {}
        ext = params.get("extend_solenoid", "")
        ret = params.get("retract_solenoid", "")
        if ext or ret:
            tag = "/".join(p for p in (ext, ret) if p)
            _text(ctx, (body_x0 + body_x1) / 2.0, body_y1_label(body_y0, body_h), tag, cls="pin-lbl", size=9.5, weight=500)
        _text(ctx, (body_x0 + body_x1) / 2.0, body_y0 - 5, comp.label, cls="var-lbl")
        return

    # -- IEC 60617 electromechanical / power / annotation glyphs (v0.9.9) ---

    if code in ("1", "8"):
        # Drawing graphics (1) / text-graphic annotations (8): no electrical
        # glyph and never a dashed fallback box — empty "0" placeholder
        # markers render nothing at all, real text renders subtly.
        lbl = comp.label.strip()
        if lbl and lbl != "0":
            _text(ctx, px, py + 4, lbl, cls="pin-lbl", size=10.5, weight=500, anchor="start")
        return

    if code == "3005":
        # 3-phase supply bar: L1/L2/L3/PE terminals at dx = 0, 6, 12, 18
        bar_x0 = ctx.px(comp.x - 12.0, comp.y)[0]
        bar_x1 = ctx.px(comp.x + 18.0, comp.y)[0]
        ctx.add(
            f'<rect x="{bar_x0:.1f}" y="{py - 4:.1f}" width="{bar_x1 - bar_x0:.1f}" '
            f'height="8" rx="0" class="sym" fill="none"/>'
        )
        for dx, name, rcls in (
            (0.0, "L1", "rail-l"),
            (6.0, "L2", "rail-l"),
            (12.0, "L3", "rail-l"),
            (18.0, "PE", "rail-pe"),
        ):
            tx = ctx.px(comp.x + dx, comp.y)[0]
            ctx.add(f'<circle cx="{tx:.1f}" cy="{py:.1f}" r="2.6" class="{rcls}" fill="currentColor"/>')
            _text(ctx, tx, py + 14, name, cls=rcls, size=9.5, weight=700)
        if comp.label:
            _text(ctx, bar_x0, py - 8, comp.label, cls="var-lbl", size=11.5, anchor="start")
        return

    if code in ("1000", "1001"):
        # 3-phase motors: circle + M/3~ with a top terminal row (U1/V1/W1/PE);
        # star-delta adds a second bottom terminal row (W2/U2/V2).
        cx, cy = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0
        r = min(bx1 - bx0, by1 - by0) / 2.0
        if r < 24.0:
            cx, cy, r = px, py + 24.0, 48.0
        ctx.add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" class="sym" fill="none"/>')
        _text(ctx, cx, cy + 4, "M", cls="var-lbl", size=13, weight=700)
        _text(ctx, cx, cy + r / 2.0 + 6, "3~", cls="pin-lbl", size=10, weight=500)
        names = _pinlbls(comp)
        for k, dx in enumerate((0.0, 6.0, 12.0, 18.0)):
            tx = ctx.px(comp.x + dx, comp.y)[0]
            _pin(ctx, tx, py)
            if len(names) > 1 + k and names[1 + k]:
                _text(ctx, tx, py - 8, names[1 + k], cls="pin-lbl", size=9.5, weight=500)
        if code == "1001":
            y_low = ctx.px(comp.x, comp.y + 24.0)[1]
            for k, dx in enumerate((0.0, 6.0, 12.0)):
                tx = ctx.px(comp.x + dx, comp.y)[0]
                _pin(ctx, tx, y_low)
                if len(names) > 4 + k and names[4 + k]:
                    _text(ctx, tx, y_low + 12, names[4 + k], cls="pin-lbl", size=9.5, weight=500)
        _text(ctx, cx, by1 + 12, comp.label, cls="var-lbl")
        return

    if code in ("2001", "5003", "6007"):
        # 3-pole power devices: poles at dx = 0, 6, 12 with terminal rows at
        # dy = 0 (top) and dy = by+h (bottom).
        names = _pinlbls(comp)
        span = comp.by + comp.h
        if span < 8.0:
            span = 12.0
        y_bot = ctx.px(comp.x, comp.y + span)[1]
        mid = (py + y_bot) / 2.0
        xs = [ctx.px(comp.x + 6.0 * k, comp.y)[0] for k in range(3)]
        for k, sx in enumerate(xs):
            if code == "2001":
                _contact_v(ctx, sx, py, y_bot, nc=False)
            elif code == "5003":
                ctx.add(f'<line x1="{sx:.1f}" y1="{py:.1f}" x2="{sx:.1f}" y2="{mid - 10:.1f}" class="sym"/>')
                ctx.add(f'<line x1="{sx:.1f}" y1="{mid + 10:.1f}" x2="{sx:.1f}" y2="{y_bot:.1f}" class="sym"/>')
                ctx.add(f'<rect x="{sx - 5:.1f}" y="{mid - 10:.1f}" width="10" height="20" rx="0" class="sym" fill="none"/>')
                ctx.add(f'<line x1="{sx:.1f}" y1="{mid - 10:.1f}" x2="{sx:.1f}" y2="{mid + 10:.1f}" class="sym"/>')
            else:  # 6007 thermal overload: stepped bimetallic element
                ctx.add(f'<line x1="{sx:.1f}" y1="{py:.1f}" x2="{sx:.1f}" y2="{mid - 10:.1f}" class="sym"/>')
                ctx.add(f'<line x1="{sx:.1f}" y1="{mid + 10:.1f}" x2="{sx:.1f}" y2="{y_bot:.1f}" class="sym"/>')
                ctx.add(f'<rect x="{sx - 5:.1f}" y="{mid - 10:.1f}" width="10" height="20" rx="0" class="sym" fill="none"/>')
                ctx.add(
                    f'<path d="M {sx - 5:.1f} {mid - 5:.1f} h 5 v 5 h 5 v 5 h 5" '
                    f'class="sym" fill="none"/>'
                )
            _pin(ctx, sx, py)
            _pin(ctx, sx, y_bot)
            if len(names) > 1 + k and names[1 + k]:
                _text(ctx, sx, py - 6, names[1 + k], cls="pin-lbl", size=9.5, weight=500)
            if len(names) > 4 + k and names[4 + k]:
                _text(ctx, sx, y_bot + 12, names[4 + k], cls="pin-lbl", size=9.5, weight=500)
        if code == "2001":  # dashed mechanical link across the three poles
            ctx.add(f'<line x1="{xs[0]:.1f}" y1="{mid:.1f}" x2="{xs[2]:.1f}" y2="{mid:.1f}" class="act"/>')
        _text(ctx, xs[2] + 8, mid + 4, comp.label, cls="var-lbl", anchor="start")
        return

    if code in ("2006", "5000"):
        # 1-pole horizontal power devices: pins at (0,0) and (bx+w, 0).
        names = _pinlbls(comp)
        x1 = ctx.px(comp.x + comp.bx + comp.w, comp.y)[0]
        if x1 <= px + 8.0:
            x1 = px + 48.0
        mid = (px + x1) / 2.0
        if code == "2006":
            _contact(ctx, px, py, x1, nc=False)
        else:  # IEC fuse: rectangle with the conductor through-line
            ctx.add(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{mid - 10:.1f}" y2="{py:.1f}" class="sym"/>')
            ctx.add(f'<line x1="{mid + 10:.1f}" y1="{py:.1f}" x2="{x1:.1f}" y2="{py:.1f}" class="sym"/>')
            ctx.add(f'<rect x="{mid - 10:.1f}" y="{py - 6:.1f}" width="20" height="12" rx="0" class="sym" fill="none"/>')
            ctx.add(f'<line x1="{mid - 10:.1f}" y1="{py:.1f}" x2="{mid + 10:.1f}" y2="{py:.1f}" class="sym"/>')
        _pin(ctx, px, py)
        _pin(ctx, x1, py)
        if len(names) > 1 and names[1]:
            _text(ctx, px, py + 14, names[1], cls="pin-lbl", size=9.5, weight=500)
        if len(names) > 2 and names[2]:
            _text(ctx, x1, py + 14, names[2], cls="pin-lbl", size=9.5, weight=500)
        _text(ctx, mid, py - 12, comp.label, cls="var-lbl", size=10.5)
        return

    if code in ("7000", "7001", "7004", "7005", "7006", "7008", "7009", "8001", "8017"):
        # Auxiliary / timer / pushbutton / overload contacts. Orientation
        # follows the symbol box: a box reaching right of the anchor is a
        # horizontal device, anything else is vertical.
        names = _pinlbls(comp)
        nc = code in ("7001", "7005", "7009", "8001", "8017") or code == "7006"
        timer = code in ("7004", "7005", "7006", "7008", "7009")
        off_delay = code in ("7008", "7009")
        horizontal = comp.bx + comp.w >= 12.0
        if horizontal:
            x1 = ctx.px(comp.x + comp.bx + comp.w, comp.y)[0]
            if x1 <= px + 8.0:
                x1 = px + 48.0
            mid = (px + x1) / 2.0
            _contact(ctx, px, py, x1, nc=nc)
            _pin(ctx, px, py)
            _pin(ctx, x1, py)
            if timer:
                _timer_arc(ctx, mid, py - 8, off_delay)
            if code == "8001":
                ctx.add(
                    f'<rect x="{mid - 4:.1f}" y="{py - 15:.1f}" width="8" height="6" '
                    f'rx="1" class="sym" fill="none"/>'
                )
                ctx.add(f'<line x1="{mid:.1f}" y1="{py - 9:.1f}" x2="{mid:.1f}" y2="{py - 3:.1f}" class="act"/>')
                ctx.add(f'<line x1="{mid:.1f}" y1="{py - 19:.1f}" x2="{mid:.1f}" y2="{py - 29:.1f}" class="sym"/>')
            if code == "8017":
                ctx.add(f'<rect x="{mid - 2:.1f}" y="{py - 9:.1f}" width="9" height="5" rx="0" class="sym" fill="none"/>')
            if len(names) > 1 and names[1]:
                _text(ctx, px - 4, py + 14, names[1], cls="pin-lbl", size=9.5, anchor="end", weight=500)
            if len(names) > 2 and names[2]:
                _text(ctx, x1 + 4, py + 14, names[2], cls="pin-lbl", size=9.5, anchor="start", weight=500)
            _text(ctx, mid, py - 20 if code == "8001" else py - 12, comp.label, cls="var-lbl", size=10.5)
        else:
            y_bot = ctx.px(comp.x, comp.y + comp.by + comp.h)[1]
            if y_bot <= py + 8.0:
                y_bot = py + 48.0
            mid = (py + y_bot) / 2.0
            _contact_v(ctx, px, py, y_bot, nc=nc)
            _pin(ctx, px, py)
            _pin(ctx, px, y_bot)
            if timer:
                _timer_arc(ctx, px, mid - 11, off_delay)
            if code == "8001":
                _actuator_pushbutton_v(ctx, px, mid)
            if code == "8017":  # thermal overload marker on the movable bar
                ctx.add(f'<rect x="{px - 2:.1f}" y="{mid - 8:.1f}" width="9" height="5" rx="0" class="sym" fill="none"/>')
            if len(names) > 1 and names[1]:
                _text(ctx, px + 5, py + 3, names[1], cls="pin-lbl", size=9.5, anchor="start", weight=500)
            if len(names) > 2 and names[2]:
                _text(ctx, px + 5, y_bot - 4, names[2], cls="pin-lbl", size=9.5, anchor="start", weight=500)
            _text(ctx, px + 14, mid + 4, comp.label, cls="var-lbl", anchor="start")
        return

    if code in ("9000", "9004", "9005"):
        # IEC rectangular coil box (A1/A2); timer coils add the X-box (TON,
        # 9004) / filled-box (TOF, 9005) marker inside.
        names = _pinlbls(comp)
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
            _text(ctx, px - 13, py + 3, names[1], cls="pin-lbl", size=9.5, anchor="end", weight=500)
        if len(names) > 2 and names[2]:
            _text(ctx, px - 13, y_bot - 4, names[2], cls="pin-lbl", size=9.5, anchor="end", weight=500)
        _text(ctx, px + 14, mid + 4, comp.label, cls="var-lbl", anchor="start")
        _pin(ctx, px, py)
        _pin(ctx, px, y_bot)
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

    # 44px title banner: wrapped in <g class="svg-hdr"> so the inline dossier
    # can hide/crop it (the sheet-head strip already carries title + pills)
    # while standalone exports and PNG/SVG saves restore it from the group.
    ctx.add('<g class="svg-hdr">')
    ctx.add(f'<rect x="0" y="0" width="{ctx.w:.1f}" height="{HEADER_H:.1f}" class="hdr-band"/>')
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
        f'<rect x="{ctx.w - 74:.1f}" y="{HEADER_H / 2 - 10:.1f}" width="58" height="20" rx="3" '
        f'class="hdr-pill"/>'
    )
    _text(ctx, ctx.w - 45, HEADER_H / 2 + 4, "CADe_SIMU", cls="hdr-pill-txt", size=10, weight=700)
    ctx.add(f'<line x1="0" y1="{HEADER_H:.1f}" x2="{ctx.w:.1f}" y2="{HEADER_H:.1f}" class="hdr-div"/>')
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
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{ctx.w:.1f}" height="{ctx.h:.1f}" '
        f'viewBox="0 0 {ctx.w:.1f} {ctx.h:.1f}" class="cimu-sheet-svg" role="img" '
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
