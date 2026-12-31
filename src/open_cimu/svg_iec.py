"""Pure presentation facade and dispatcher for IEC 60617 SVG glyphs."""

from __future__ import annotations

from xml.sax.saxutils import escape as xml_escape  # noqa: F401 - compatibility re-export

from open_cimu.svg_iec_common import (
    MONO,
    _render_graphic_annotation,
    _render_rail_ln,
    _render_supply_bar,
    pin_names,
    svg_contact,
    svg_contact_v,
    svg_mushroom_actuator_v,  # noqa: F401 - compatibility re-export
    svg_pin,
    svg_pushbutton_actuator_v,  # noqa: F401 - compatibility re-export
    svg_roller_actuator_v,  # noqa: F401 - compatibility re-export
    svg_text,
    svg_timer_arc,  # noqa: F401 - compatibility re-export
)
from open_cimu.svg_iec_controls import (
    _render_aux_contact,
    _render_coil_box,
    _render_pilot_relay,
    _render_pushbutton,
    _render_solenoid,
)
from open_cimu.svg_iec_extra import (
    render_breaker,
    render_changeover,
    render_contactor_panel,
    render_control_block,
    render_panel_breaker,
    render_panel_button,
    render_phase_monitor,
    render_sensor,
    render_transformer_psu,
)
from open_cimu.svg_iec_motors import (
    _render_1pole_power,
    _render_motor_2term,
    _render_motor_3phase,
    _render_multipole_power,
)

_HANDLERS = {
    "1": _render_graphic_annotation,
    "2": _render_graphic_annotation,
    "3": _render_graphic_annotation,
    "4": _render_graphic_annotation,
    "5": _render_graphic_annotation,
    "6": _render_graphic_annotation,
    "8": _render_graphic_annotation,
    "20000": _render_graphic_annotation,
    "1000": _render_motor_3phase,
    "1001": _render_motor_3phase,
    "1002": _render_motor_2term,
    "2000": _render_multipole_power,
    "2001": _render_multipole_power,
    "2006": _render_1pole_power,
    "2008": _render_multipole_power,
    "3000": _render_rail_ln,
    "3001": _render_rail_ln,
    "3002": _render_rail_ln,
    "3004": _render_supply_bar,
    "3005": _render_supply_bar,
    "3007": _render_supply_bar,
    "3011": _render_supply_bar,
    "3012": render_transformer_psu,
    "3013": render_transformer_psu,
    "3014": render_transformer_psu,
    "5000": _render_1pole_power,
    "5001": _render_multipole_power,
    "5002": _render_multipole_power,
    "5003": _render_multipole_power,
    "5008": _render_multipole_power,
    "6000": render_breaker,
    "6001": render_breaker,
    "6002": render_breaker,
    "6003": render_breaker,
    "6006": render_breaker,
    "6007": _render_multipole_power,
    "6008": render_breaker,
    "6009": render_breaker,
    "6010": render_breaker,
    "6011": render_breaker,
    "6017": render_panel_breaker,
    "7000": _render_aux_contact,
    "7001": _render_aux_contact,
    "7004": _render_aux_contact,
    "7005": _render_aux_contact,
    "7006": _render_aux_contact,
    "7007": _render_aux_contact,
    "7008": _render_aux_contact,
    "7009": _render_aux_contact,
    "7018": render_contactor_panel,
    "7500": render_sensor,
    "7501": render_sensor,
    "7506": render_sensor,
    "7512": render_sensor,
    "7513": render_sensor,
    "7520": render_sensor,
    "7526": render_sensor,
    "7532": render_sensor,
    "7551": render_sensor,
    "7559": render_sensor,
    "8000": _render_pushbutton,
    "8001": _render_aux_contact,
    "8004": _render_pushbutton,
    "8005": _render_pushbutton,
    "8008": _render_pushbutton,
    "8009": _render_pushbutton,
    "8011": render_changeover,
    "8012": _render_pushbutton,
    "8013": _render_pushbutton,
    "8014": render_changeover,
    "8016": _render_aux_contact,
    "8017": _render_aux_contact,
    "8018": render_changeover,
    "8023": render_panel_button,
    "8100": render_control_block,
    "9000": _render_coil_box,
    "9003": _render_solenoid,
    "9004": _render_coil_box,
    "9005": _render_coil_box,
    "9008": _render_pilot_relay,
    "9009": _render_pilot_relay,
    "9013": _render_pilot_relay,
    "9041": render_phase_monitor,
}


def render_iec_component(ctx, comp) -> bool:
    """Render one IEC 60617 electromechanical component onto the sheet.

    Returns ``True`` when the code was handled here, ``False`` when the
    sheet renderer should fall back to its PLC / pneumatic / ladder / gate
    glyphs or the labeled bounding-box fallback.
    """
    handler = _HANDLERS.get(comp.type_code)
    if handler is None:
        return False
    handler(ctx, comp)
    return True


__all__ = [
    "MONO",
    "pin_names",
    "render_iec_component",
    "svg_contact",
    "svg_contact_v",
    "svg_pin",
    "svg_text",
]
