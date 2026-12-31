"""Backward-compatible facade for supplemental IEC SVG glyphs."""

from xml.sax.saxutils import escape as xml_escape

from open_cimu.svg_iec_extra_common import MONO
from open_cimu.svg_iec_extra_controls import (
    render_changeover,
    render_contactor_panel,
    render_control_block,
    render_panel_breaker,
    render_panel_button,
    render_phase_monitor,
    render_sensor,
)
from open_cimu.svg_iec_extra_power import render_breaker, render_transformer_psu

__all__ = [
    "MONO",
    "render_breaker",
    "render_changeover",
    "render_contactor_panel",
    "render_control_block",
    "render_panel_breaker",
    "render_panel_button",
    "render_phase_monitor",
    "render_sensor",
    "render_transformer_psu",
    "xml_escape",
]
