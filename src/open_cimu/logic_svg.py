"""Backward-compatible facade for IEC 61131-3 LAD/FBD SVG rendering."""

from __future__ import annotations

from open_cimu.logic_svg_common import (
    HEADER_HEIGHT,
    MIN_LAD_WIDTH,
    WIDE_SVG_THRESHOLD,  # noqa: F401 - compatibility re-export
)
from open_cimu.logic_svg_expr import And, Const, Expr, Not, Or, Ton, Var, parse_expression
from open_cimu.logic_svg_fbd import render_rung_fbd_svg
from open_cimu.logic_svg_lad import render_rung_lad_svg
from open_cimu.model import RungEquation


def render_logic_svgs(
    equations: list[RungEquation],
    mode: str = "lad",
    theme: str = "light",
) -> list[str]:
    """Render SVGs for every solved equation in ``equations``."""
    renderer = render_rung_lad_svg if mode.lower() == "lad" else render_rung_fbd_svg
    return [
        renderer(eq, idx, theme=theme) for idx, eq in enumerate(equations, start=1) if eq.solved
    ]


__all__ = [
    "HEADER_HEIGHT",
    "MIN_LAD_WIDTH",
    "And",
    "Const",
    "Expr",
    "Not",
    "Or",
    "Ton",
    "Var",
    "parse_expression",
    "render_logic_svgs",
    "render_rung_fbd_svg",
    "render_rung_lad_svg",
]
