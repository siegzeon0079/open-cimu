"""Backward-compatible pure SVG automation glyph dispatcher."""

from xml.sax.saxutils import escape as xml_escape  # noqa: F401 - compatibility re-export

from open_cimu.svg_automation_common import MONO  # noqa: F401 - compatibility re-export
from open_cimu.svg_automation_process import (
    _render_autotransformer,
    _render_drive_controller,
    _render_ladder_counter,
    _render_ladder_timer,
    _render_machine,
    _render_resistor_bank,
)
from open_cimu.svg_automation_structures import (
    _render_grafcet_action,
    _render_grafcet_initial_step,
    _render_grafcet_link_node,
    _render_grafcet_step,
    _render_grafcet_tag_marker,
    _render_grafcet_transition,
    _render_plc_module,
    _render_plc_terminal_strip,
    _render_terminal_marker,
)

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
