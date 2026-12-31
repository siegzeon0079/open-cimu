"""Component glyph dispatch for the full-sheet SVG renderer."""

from __future__ import annotations

from open_cimu.render_svg_common import (
    _RAIL_CLASS,
    _RAIL_PLACEHOLDER_LABELS,
    _RAIL_TEXT,
    CYL_ROD_FRACTION,
    _coil,
    _contact,
    _fn_box,
    _plc_terminal_text,
    _SheetCtx,
    _u,
    body_y1_label,
)
from open_cimu.svg_automation import render_automation_component
from open_cimu.svg_iec import render_iec_component
from open_cimu.svg_iec import svg_pin as _pin
from open_cimu.svg_iec import svg_text as _text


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
        ctx.add(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2.6" class="{_RAIL_CLASS[code]}" fill="currentColor"/>'
        )
        if two_pin:
            ctx.add(
                f'<circle cx="{pin2[0]:.1f}" cy="{py:.1f}" r="2.6" class="{_RAIL_CLASS[code]}" fill="currentColor"/>'
            )
            _text(
                ctx,
                px - 4,
                py + 4,
                _RAIL_TEXT[code][0],
                cls=_RAIL_CLASS[code],
                size=11.5,
                anchor="end",
            )
            _text(
                ctx,
                pin2[0] + 4,
                py + 4,
                _RAIL_TEXT[code][-1],
                cls=_RAIL_CLASS[code],
                size=11.5,
                anchor="start",
            )
        else:
            _text(
                ctx,
                px - 4,
                py + 4,
                _RAIL_TEXT[code],
                cls=_RAIL_CLASS[code],
                size=11.5,
                anchor="end",
            )
        if comp.label.strip() not in _RAIL_PLACEHOLDER_LABELS:
            _text(
                ctx,
                px + (pin2[0] - px if two_pin else 24.0),
                py - 6,
                comp.label,
                cls="var-lbl",
                size=11.5,
            )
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
        ctx.add(
            f'<line x1="{bx1:.1f}" y1="{q_pin[1]:.1f}" x2="{q_pin[0]:.1f}" y2="{q_pin[1]:.1f}" class="sym"/>'
        )
        _text(ctx, px - 4, py + 3, "IN", cls="pin-lbl", size=10.5, anchor="end", weight=500)
        _text(
            ctx,
            q_pin[0] + 4,
            q_pin[1] + 3,
            "Q",
            cls="pin-lbl",
            size=10.5,
            anchor="start",
            weight=500,
        )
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
        ctx.add(
            f'<line x1="{in2[0]:.1f}" y1="{in2[1]:.1f}" x2="{bx0:.1f}" y2="{in2[1]:.1f}" class="sym"/>'
        )
        ctx.add(
            f'<line x1="{bx1:.1f}" y1="{out[1]:.1f}" x2="{out[0]:.1f}" y2="{out[1]:.1f}" class="sym"/>'
        )
        _text(ctx, px - 4, py + 3, "IN1", cls="pin-lbl", size=10.5, anchor="end", weight=500)
        _text(
            ctx, in2[0] - 4, in2[1] + 3, "IN2", cls="pin-lbl", size=10.5, anchor="end", weight=500
        )
        _text(
            ctx, out[0] + 4, out[1] + 3, "OUT", cls="pin-lbl", size=10.5, anchor="start", weight=500
        )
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
            ctx.add(
                f'<rect x="{tx - 3:.1f}" y="{ty - 3:.1f}" width="6" height="6" rx="0" class="plc-pin"/>'
            )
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
            _text(
                ctx,
                (body_x0 + body_x1) / 2.0,
                body_y1_label(body_y0, body_h),
                tag,
                cls="pin-lbl",
                size=9.5,
                weight=500,
            )
        _text(ctx, (body_x0 + body_x1) / 2.0, body_y0 - 5, comp.label, cls="var-lbl")
        return

    # Graceful fallback: clean labeled bounding box
    ctx.add(
        f'<rect x="{bx0:.1f}" y="{by0:.1f}" width="{bx1 - bx0:.1f}" height="{by1 - by0:.1f}" '
        f'rx="2" class="fallback"/>'
    )
    _text(
        ctx,
        (bx0 + bx1) / 2.0,
        (by0 + by1) / 2.0 - 2,
        comp.label or f"REC {comp.rec_id}",
        cls="var-lbl",
    )
    _text(
        ctx,
        (bx0 + bx1) / 2.0,
        (by0 + by1) / 2.0 + 10,
        f"#{code}",
        cls="pin-lbl",
        size=9.5,
        weight=500,
    )
