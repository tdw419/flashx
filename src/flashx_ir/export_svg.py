"""Deterministic SVG exporter over the flashx_ir document model (rung002).

docs/UI_SPEC.md section 6 "OUTPUT FORMAT (DECIDED)": core rungs emit a
modern open format first (SVG), SWF6 as a later rung. Stdlib only; SVG is
emitted as plain strings (no xml.etree — its pretty-printing varies between
Python versions). Byte-stability rules:

- fixed attribute order (xmlns/width/height/viewBox; d/fill/...),
- floats formatted to 2 decimals, trailing zeros stripped, locale-free,
- alpha 255 OMITS the *-opacity attribute (shortest stable form),
- layers render in order, depth slots ascending within a layer,
- keyframe shapes render in list order, then placements by depth,
- symbol timelines render their first (lowest-index) keyframe,
- nested PlacedInstances compose parent*child matrices,
- no timestamps, no whitespace variation, trailing newline.

Rendering model:
- A PlacedInstance resolves symbol_name in the scene library (unknown
  name or a symbol cycle raise ValueError). The instance's transform is
  composed with its parent's and applied directly to path coordinates
  (no transform="" attributes are emitted).
- The first segment anchor of an outline is the first edge's control
  point; each edge then emits one "Q cx cy x y" segment per the IR
  convention (a consecutive edge's control starts where the previous
  edge ends). Empty outlines emit no path.
"""

from __future__ import annotations

from typing import List, Tuple

from flashx_ir.model import (
    Color,
    Document,
    Keyframe,
    PlacedInstance,
    Shape,
    TransformMatrix,
)

__all__ = ["export_svg"]

_SVG_NS = "http://www.w3.org/2000/svg"


def _fmt(v: float) -> str:
    """Fixed 2-decimal formatting, trailing zeros stripped, locale-free."""
    s = f"{float(v):.2f}".rstrip("0").rstrip(".")
    if s in ("", "-", "-0"):
        return "0"
    return s


def _hex(c: Color) -> str:
    return f"#{c.r:02x}{c.g:02x}{c.b:02x}"


def _opacity(c: Color, attr: str) -> str:
    """Alpha 255 omits the attribute entirely (byte-stability over generality)."""
    if c.a == 255:
        return ""
    return f' {attr}="{_fmt(c.a / 255)}"'


def _apply(m: TransformMatrix, x: float, y: float) -> Tuple[float, float]:
    """Apply [a c tx; b d ty] to (x, y): x' = a*x + c*y + tx, y' = b*x + d*y + ty."""
    return (m.a * x + m.c * y + m.tx, m.b * x + m.d * y + m.ty)


def _compose(parent: TransformMatrix, child: TransformMatrix) -> TransformMatrix:
    """parent * child: child maps symbol-local coords, parent maps to stage."""
    return TransformMatrix(
        a=parent.a * child.a + parent.c * child.b,
        b=parent.b * child.a + parent.d * child.b,
        c=parent.a * child.c + parent.c * child.d,
        d=parent.b * child.c + parent.d * child.d,
        tx=parent.a * child.tx + parent.c * child.ty + parent.tx,
        ty=parent.b * child.tx + parent.d * child.ty + parent.ty,
    )


def _emit_shape(lines: List[str], shape: Shape, m: TransformMatrix) -> None:
    if not shape.outline:
        return
    sx, sy = _apply(m, *shape.outline[0].control)
    parts = [f"M {_fmt(sx)} {_fmt(sy)}"]
    for edge in shape.outline:
        cx, cy = _apply(m, *edge.control)
        ex, ey = _apply(m, *edge.end)
        parts.append(f"Q {_fmt(cx)} {_fmt(cy)} {_fmt(ex)} {_fmt(ey)}")
    parts.append("Z")
    attrs = f' d="{" ".join(parts)}" fill="{_hex(shape.fill)}"{_opacity(shape.fill, "fill-opacity")}'
    if shape.stroke_width is not None and shape.stroke_color is not None:
        attrs += (
            f' stroke="{_hex(shape.stroke_color)}"{_opacity(shape.stroke_color, "stroke-opacity")}'
            f' stroke-width="{_fmt(shape.stroke_width)}"'
        )
    lines.append(f"<path{attrs}/>")


def _emit_keyframe(
    lines: List[str], kf: Keyframe, m: TransformMatrix, library: dict, chain: tuple
) -> None:
    for shape in kf.shapes:
        _emit_shape(lines, shape, m)
    for inst in sorted(kf.placements, key=lambda p: p.depth):
        _emit_instance(lines, inst, m, library, chain)


def _emit_instance(
    lines: List[str],
    inst: PlacedInstance,
    parent: TransformMatrix,
    library: dict,
    chain: tuple,
) -> None:
    if inst.symbol_name not in library:
        raise ValueError(f"unknown symbol {inst.symbol_name!r}")
    if inst.symbol_name in chain:
        raise ValueError(f"symbol cycle at {inst.symbol_name!r}: {chain}")
    m = _compose(parent, inst.transform)
    symbol = library[inst.symbol_name]
    keyframes = symbol.timeline.keyframes
    if not keyframes:
        return
    kf = min(keyframes, key=lambda k: k.index)
    _emit_keyframe(lines, kf, m, library, chain + (inst.symbol_name,))


def export_svg(doc: Document) -> str:
    """Render a Document to a standalone, byte-deterministic <svg> string."""
    lines: List[str] = []
    w, h = _fmt(doc.stage_width), _fmt(doc.stage_height)
    lines.append(
        f'<svg xmlns="{_SVG_NS}" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
    )
    bg = doc.background_color
    lines.append(
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="{_hex(bg)}"{_opacity(bg, "fill-opacity")}/>'
    )
    scene = doc.scene
    for layer in scene.layers:
        for depth in layer.ordered_depths():
            _emit_instance(lines, layer.slots[depth], TransformMatrix.identity(), scene.library, ())
    lines.append("</svg>")
    return "\n".join(lines) + "\n"
