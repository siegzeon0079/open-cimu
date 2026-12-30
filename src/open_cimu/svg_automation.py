"""Pure SVG automation-domain glyph renderers (presentation only).

Covers the corpus-verified automation families dispatched from the sheet
renderer: IEC 61131-3 ladder timer/counter blocks, motors/generators and
power equipment (resistor bank, autotransformer, drive controller), IEC
60848 GRAFCET steps/transitions/actions, and the generic PLC terminal
strips / module.

The module imports nothing but ``xml.sax.saxutils`` — solvers, diagnostics,
and cross-reference engines stay out by construction, so every glyph stays
pure geometry over an opaque sheet context (``ctx.px()`` / ``ctx.add()``).
"""

from __future__ import annotations

from xml.sax.saxutils import escape as xml_escape

MONO = "ui-monospace, 'Cascadia Code', 'JetBrains Mono', Consolas, monospace"

# Machine glyph identity per code: (center letter, current marker)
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


# ---------------------------------------------------------------------------
# Local presentation primitives (module stays import-pure by contract)
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# IEC 61131-3 ladder blocks
# ---------------------------------------------------------------------------

def _render_ladder_timer(ctx, comp) -> None:
    """Ladder timer blocks 10067/10068/10069: IN -> Q with time base + preset.

    Verified geometry (e.g. record 279 of the tank-control corpus): anchor
    ``IN=(x, y)``, output ``Q=(x+15, y+6)``, box ``(-3, -9, 21, 15)``.
    """
    px, py = ctx.px(comp.x, comp.y)
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    q_pin = ctx.px(comp.x + 15, comp.y + 6)
    _fn_box(ctx, bx0, by0, bx1, by1, "TIMER")
    ctx.add(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{bx0:.1f}" y2="{py:.1f}" class="sym"/>')
    ctx.add(
        f'<line x1="{bx1:.1f}" y1="{q_pin[1]:.1f}" x2="{q_pin[0]:.1f}" '
        f'y2="{q_pin[1]:.1f}" class="sym"/>'
    )
    _text(ctx, px - 4, py + 3, "IN", cls="pin-lbl", size=10.5, anchor="end", weight=500)
    _text(ctx, q_pin[0] + 4, q_pin[1] + 3, "Q", cls="pin-lbl", size=10.5, anchor="start", weight=500)
    params = comp.params or {}
    pt = params.get("preset", "")
    tb = params.get("time_base", "")
    body = f"PT={pt}" if pt else "PT=?"
    if tb:
        body += f" TB={tb}"
    _text(ctx, (bx0 + bx1) / 2.0, by1 - 4, body, cls="pin-lbl", size=10.5, weight=500)
    _text(ctx, (bx0 + bx1) / 2.0, by0 - 5, comp.label, cls="inst-lbl", size=10.5)
    _pin(ctx, px, py)
    _pin(ctx, q_pin[0], q_pin[1])


def _render_ladder_counter(ctx, comp) -> None:
    """Ladder counter block 10063: R/C/D inputs, Q output, preset/accum."""
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    mid_x, mid_y = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0
    _fn_box(ctx, bx0, by0, bx1, by1, "COUNTER")
    params = comp.params or {}
    # Input pin tags stacked along the left inner edge, Q on the right edge
    for name, ty in (
        (params.get("r", "R"), mid_y - 18.0),
        (params.get("c", "C"), mid_y - 2.0),
        (params.get("d", "D"), mid_y + 14.0),
    ):
        _text(ctx, bx0 + 12, ty, name or "?", cls="pin-lbl", size=9.5, anchor="start", weight=500)
    _text(ctx, bx1 - 12, mid_y - 2.0, params.get("q", "Q"), cls="pin-lbl", size=9.5,
          anchor="end", weight=500)
    pv = params.get("preset", "")
    cv = params.get("accum", "")
    body = f"PV={pv}" if pv else "PV=?"
    if cv:
        body += f" CV={cv}"
    _text(ctx, mid_x, by1 - 6, body, cls="pin-lbl", size=9.5, weight=500)
    _text(ctx, mid_x, by0 - 5, comp.label, cls="inst-lbl", size=10.5)


# ---------------------------------------------------------------------------
# Motors / generators / power equipment
# ---------------------------------------------------------------------------

def _render_machine(ctx, comp) -> None:
    """IEC 60617 rotating machine: circle + M/G letter + current marker.

    Terminal tags come from the record's pin subfields: PE ties to the right
    side, the remaining tags split top/bottom rows around the circle.
    """
    letter, marker = _MACHINE_KIND[comp.type_code]
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    cx, cy = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0
    r = max(8.0, min(bx1 - bx0, by1 - by0) / 2.0 - 8.0)
    ctx.add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" class="sym" fill="none"/>')
    _text(ctx, cx, cy + 2, letter, cls="var-lbl", size=13, weight=700)
    _text(ctx, cx, cy + r / 2.0 + 6, marker, cls="pin-lbl", size=10, weight=500)
    names = [n for n in _pin_names(comp) if n != "PE"]
    top, bottom = names[: (len(names) + 1) // 2], names[(len(names) + 1) // 2 :]
    for row, ry in ((top, by0 - 6), (bottom, by1 + 12)):
        for k, name in enumerate(row):
            tx = bx0 + (bx1 - bx0) * ((k + 1) / (len(row) + 1)) if row else bx0
            _text(ctx, tx, ry, name, cls="pin-lbl", size=9.5, weight=500)
    if "PE" in _pin_names(comp):
        _text(ctx, bx1 + 6, cy + 3, "PE", cls="pin-lbl", size=9.5, anchor="start", weight=500)
    _text(ctx, cx, by0 - 18, comp.label, cls="var-lbl", size=11.5)


def _render_resistor_bank(ctx, comp) -> None:
    """3-phase resistor bank 1051: one IEC resistor rectangle per phase."""
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    names = _pin_names(comp)
    top, bottom = names[:3], names[3:6]
    step = (bx1 - bx0) / 4.0
    for k in range(3):
        tx = bx0 + step * (k + 1)
        ctx.add(
            f'<rect x="{tx - 7:.1f}" y="{(by0 + by1) / 2.0 - 7:.1f}" width="14" height="14" '
            f'rx="0" class="sym" fill="none"/>'
        )
        ctx.add(f'<line x1="{tx:.1f}" y1="{by0:.1f}" x2="{tx:.1f}" y2="{(by0 + by1) / 2.0 - 7:.1f}" class="sym"/>')
        ctx.add(f'<line x1="{tx:.1f}" y1="{(by0 + by1) / 2.0 + 7:.1f}" x2="{tx:.1f}" y2="{by1:.1f}" class="sym"/>')
        _text(ctx, tx, by0 - 6, top[k] if k < len(top) else "", cls="pin-lbl", size=9.5, weight=500)
        _text(ctx, tx, by1 + 12, bottom[k] if k < len(bottom) else "", cls="pin-lbl",
              size=9.5, weight=500)
    _text(ctx, (bx0 + bx1) / 2.0, by0 - 18, comp.label, cls="var-lbl", size=11.5)


def _render_autotransformer(ctx, comp) -> None:
    """3-phase autotransformer 1052: one tapped inductor column per phase."""
    px, py = ctx.px(comp.x, comp.y)
    names = _pin_names(comp)  # 1/4/7 top taps, 2/5/8 mid taps, 3/6/9 bottom
    top, mid, bottom = names[:3], names[3:6], names[6:9]
    col = 18.0
    base_x = px - col
    top_y, bot_y = py - 36.0, py + 36.0
    for k in range(3):
        tx = base_x + col * k
        ctx.add(f'<line x1="{tx:.1f}" y1="{top_y:.1f}" x2="{tx:.1f}" y2="{bot_y:.1f}" class="sym"/>')
        ctx.add(
            f'<rect x="{tx - 5:.1f}" y="{py - 10:.1f}" width="10" height="20" rx="0" '
            f'class="sym" fill="none"/>'
        )
        ctx.add(f'<line x1="{tx:.1f}" y1="{py:.1f}" x2="{tx + 8:.1f}" y2="{py:.1f}" class="sym"/>')
        _text(ctx, tx, top_y - 6, top[k] if k < len(top) else "", cls="pin-lbl", size=9.5, weight=500)
        _text(ctx, tx + 10, py + 3, mid[k] if k < len(mid) else "", cls="pin-lbl", size=9.5,
              anchor="start", weight=500)
        _text(ctx, tx, bot_y + 12, bottom[k] if k < len(bottom) else "", cls="pin-lbl",
              size=9.5, weight=500)
    _text(ctx, px, top_y - 18, comp.label, cls="var-lbl", size=11.5)


def _render_drive_controller(ctx, comp) -> None:
    """Drive controller 1061: function block with terminal tags + parameters."""
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    _fn_box(ctx, bx0, by0, bx1, by1, "CTRL", hdr_h=14.0)
    names = _pin_names(comp)
    top, bottom = names[: len(names) // 2], names[len(names) // 2 :]
    for row, ry in ((top, by0 + 26), (bottom, by1 - 16)):
        for k, name in enumerate(row):
            tx = bx0 + (bx1 - bx0) * ((k + 1) / (len(row) + 1)) if row else bx0
            _text(ctx, tx, ry, name, cls="pin-lbl", size=9.5, weight=500)
    if comp.tail_extra:
        _text(ctx, (bx0 + bx1) / 2.0, by1 - 4, comp.tail_extra, cls="pin-lbl", size=8.5, weight=500)
    _text(ctx, (bx0 + bx1) / 2.0, by0 - 5, comp.label, cls="inst-lbl", size=10.5)


# ---------------------------------------------------------------------------
# IEC 60848 GRAFCET
# ---------------------------------------------------------------------------

def _render_grafcet_initial_step(ctx, comp) -> None:
    """Initial step 10100: IEC 60848 double square with the step number."""
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    _sym_rect(ctx, bx0, by0, bx1, by1)
    _sym_rect(ctx, bx0 + 6, by0 + 6, bx1 - 6, by1 - 6)
    _text(ctx, (bx0 + bx1) / 2.0, (by0 + by1) / 2.0 + 4, comp.label, cls="var-lbl",
          size=12, weight=700)


def _render_grafcet_step(ctx, comp) -> None:
    """Step 10101: IEC 60848 square with the step number."""
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    _sym_rect(ctx, bx0, by0, bx1, by1)
    _text(ctx, (bx0 + bx1) / 2.0, (by0 + by1) / 2.0 + 4, comp.label, cls="var-lbl",
          size=12, weight=700)


def _render_grafcet_transition(ctx, comp) -> None:
    """Transition 10102: horizontal bar with the condition text beside it."""
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    mid_y = (by0 + by1) / 2.0
    ctx.add(
        f'<line x1="{bx0:.1f}" y1="{mid_y:.1f}" x2="{bx1:.1f}" y2="{mid_y:.1f}" class="sym"/>'
    )
    condition = comp.tail_extra or comp.label
    _text(ctx, bx1 + 8, mid_y + 4, condition, cls="pin-lbl", size=9.5, anchor="start", weight=500)


def _render_grafcet_action(ctx, comp) -> None:
    """Action block 10103: rectangle carrying the action label."""
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    _sym_rect(ctx, bx0, by0, bx1, by1)
    _text(ctx, (bx0 + bx1) / 2.0, (by0 + by1) / 2.0 + 4, comp.label, cls="var-lbl", size=10.5)


def _render_grafcet_link_node(ctx, comp) -> None:
    """Link node 10106: degenerate point marker between chart elements."""
    px, py = ctx.px(comp.x, comp.y)
    ctx.add(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="1.8" class="pin-dot"/>')


def _render_grafcet_tag_marker(ctx, comp) -> None:
    """Step tag marker 10108: tiny square with its tag text."""
    px, py = ctx.px(comp.x, comp.y)
    ctx.add(f'<rect x="{px - 6:.1f}" y="{py - 6:.1f}" width="12" height="12" rx="0" class="sym"/>')
    _text(ctx, px, py + 4, comp.label, cls="pin-lbl", size=9.5, weight=500)


# ---------------------------------------------------------------------------
# Extra PLC blocks (generic terminal strips / module)
# ---------------------------------------------------------------------------

def _render_plc_terminal_strip(ctx, comp) -> None:
    """Terminal strip 10204 (inputs I0.x) / 10205 (outputs Q0.x).

    The channel tag renders rotated -90 degrees inside the strip so
    6-unit-spaced strips never collide horizontally.
    """
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    title = "DI" if comp.type_code == "10204" else "DQ"
    _fn_box(ctx, bx0, by0, bx1, by1, title, hdr_h=10.0)
    _text_v(ctx, (bx0 + bx1) / 2.0, (by0 + by1) / 2.0 + 14, comp.label, cls="var-lbl", size=10.5)


def _render_plc_module(ctx, comp) -> None:
    """Generic PLC module 10206: block with label + IP inside the body."""
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    mid_x, mid_y = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0
    _fn_box(ctx, bx0, by0, bx1, by1, "PLC", hdr_h=14.0)
    _text(ctx, mid_x, mid_y - 8, comp.label, cls="var-lbl", size=10.5)
    if comp.tail_extra:
        _text(ctx, mid_x, mid_y + 8, comp.tail_extra, cls="pin-lbl", size=9.5, weight=500)


# ---------------------------------------------------------------------------
# Terminal / connector markers (4003/4004/4011/4012)
# ---------------------------------------------------------------------------

def _render_terminal_marker(ctx, comp) -> None:
    """Compact terminal / connector markers verified on the local corpus.

    ``4012`` is a wire-end terminal label marker (anchor at the wire point,
    compact circle + label). ``4011`` is a vertical 2-pin terminal block /
    connector with pins at ``(0, 0)`` and ``(0, 12)``. ``4003``/``4004`` are
    the half-width and square connector markers; both draw their verified
    small body box with the terminal number.
    """
    code = comp.type_code
    px, py = ctx.px(comp.x, comp.y)
    if code == "4002":
        qx, qy = ctx.px(comp.x2, comp.y2)
        ctx.add(
            f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{qx:.1f}" y2="{qy:.1f}" '
            f'class="wire"/>'
        )
        return
    if code == "4012":
        ctx.add(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2.4" class="sym" fill="none"/>')
        _text(ctx, px - 5, py + 3.5, comp.label, cls="pin-lbl", size=9.5, anchor="end", weight=500)
        return
    if code == "4011":
        y2 = ctx.px(comp.x, comp.y + 12.0)[1]
        ctx.add(
            f'<rect x="{px - 8:.1f}" y="{py:.1f}" width="16" height="{y2 - py:.1f}" '
            f'rx="0" class="sym" fill="none"/>'
        )
        _pin(ctx, px, py)
        _pin(ctx, px, y2)
        _text(ctx, px, (py + y2) / 2.0 + 3.5, comp.label, cls="pin-lbl", size=9.5, weight=500)
        return
    x0, y0, x1, y1 = comp.box()
    bx0, by0 = ctx.px(x0, y0)
    bx1, by1 = ctx.px(x1, y1)
    _sym_rect(ctx, bx0, by0, bx1, by1)
    _text(
        ctx,
        (bx0 + bx1) / 2.0,
        (by0 + by1) / 2.0 + 3.5,
        comp.label,
        cls="pin-lbl",
        size=9.0,
        weight=500,
    )


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------

_HANDLERS = {
    "1003": _render_machine,
    "1004": _render_machine,
    "1006": _render_machine,
    "1007": _render_machine,
    "10063": _render_ladder_counter,
    "10067": _render_ladder_timer,
    "10068": _render_ladder_timer,
    "10069": _render_ladder_timer,
    "10100": _render_grafcet_initial_step,
    "10101": _render_grafcet_step,
    "10102": _render_grafcet_transition,
    "10103": _render_grafcet_action,
    "10106": _render_grafcet_link_node,
    "10108": _render_grafcet_tag_marker,
    "4002": _render_terminal_marker,
    "4003": _render_terminal_marker,
    "4004": _render_terminal_marker,
    "4011": _render_terminal_marker,
    "4012": _render_terminal_marker,
    "10204": _render_plc_terminal_strip,
    "10205": _render_plc_terminal_strip,
    "10206": _render_plc_module,
    "1051": _render_resistor_bank,
    "1052": _render_autotransformer,
    "1053": _render_machine,
    "1054": _render_machine,
    "1055": _render_machine,
    "1057": _render_machine,
    "1058": _render_machine,
    "1061": _render_drive_controller,
}


def render_automation_component(ctx, comp) -> bool:
    """Render one automation-domain component onto the sheet.

    Returns ``True`` when the code was handled here, ``False`` when the
    sheet renderer should continue with its own glyphs or the fallback box.
    """
    handler = _HANDLERS.get(comp.type_code)
    if handler is None:
        return False
    handler(ctx, comp)
    return True


__all__ = ["render_automation_component"]
