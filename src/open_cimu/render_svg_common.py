"""Sheet geometry context and SVG drawing helpers."""

from __future__ import annotations

from xml.sax.saxutils import escape as xml_escape

from open_cimu.model import ProjectDossier
from open_cimu.svg_iec import MONO
from open_cimu.svg_iec import svg_text as _text

SCALE = 4.0  # drawing units -> px

MARGIN = 16.0

HEADER_H = 44.0

CYL_ROD_FRACTION = 0.45

_RAIL_PLACEHOLDER_LABELS = ("", "-X")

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

_RAIL_PIN_CLASS = {
    "+24V": "rail-24v",
    "0V": "rail-0v",
    "L": "rail-l",
    "N": "rail-n",
    "+": "rail-24v",
    "-": "rail-0v",
    "PE": "rail-pe",
}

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
