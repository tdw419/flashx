"""Deterministic HTML5 canvas scene bundle exporter over the IR (rung003).

Emits a self-contained HTML page whose inline <script> draws the document
onto a <canvas> with plain Canvas2D calls (no frameworks, no external
assets). Stdlib only; the bundle is emitted as plain Python strings.
Byte-stability rules (mirroring export_svg so the two exporters stay
visually equivalent):

- fixed statement order, fixed header/footer byte layout,
- floats formatted to 2 decimals, trailing zeros stripped, locale-free
  (same _fmt as export_svg),
- alpha 255 renders as plain rgb(r, g, b); otherwise rgba(r, g, b, a)
  with a = alpha/255 formatted to 2 decimals,
- layers render in order, depth slots ascending within a layer,
- keyframe shapes render in list order, then placements by depth,
- symbol timelines render their first (lowest-index) keyframe,
- nested PlacedInstances compose parent*child matrices and set the
  composed matrix with one ctx.setTransform call per shape
  (canvas order a, b, c, d, e, f = IR a, b, c, d, tx, ty),
- quadratic Bezier edges emit moveTo/quadraticCurveTo natively —
  no flattening to line segments,
- no timestamps, no whitespace variation, trailing newline.

Rendering model (same semantics as export_svg):
- A PlacedInstance resolves symbol_name in the scene library (unknown
  name or a symbol cycle raise ValueError).
- The first path anchor of an outline is the first edge's control point;
  each edge then emits one quadraticCurveTo per the IR convention (a
  consecutive edge's control starts where the previous edge ends).
  Empty outlines emit no statements.
- A shape with stroke_width and stroke_color also sets strokeStyle and
  lineWidth and calls ctx.stroke() after ctx.fill().

STATIC SCENE ONLY: no animation loop, no tween rendering, no event
wiring — the script draws the root scene once and never schedules work.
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

__all__ = ["export_bundle"]


def _fmt(v: float) -> str:
    """Fixed 2-decimal formatting, trailing zeros stripped, locale-free."""
    s = f"{float(v):.2f}".rstrip("0").rstrip(".")
    if s in ("", "-", "-0"):
        return "0"
    return s


def _css(c: Color) -> str:
    """Canvas2D color string; alpha 255 renders the plain rgb form."""
    if c.a == 255:
        return f"rgb({c.r}, {c.g}, {c.b})"
    return f"rgba({c.r}, {c.g}, {c.b}, {_fmt(c.a / 255)})"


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
    lines.append(
        "ctx.setTransform("
        f"{_fmt(m.a)}, {_fmt(m.b)}, {_fmt(m.c)}, {_fmt(m.d)}, "
        f"{_fmt(m.tx)}, {_fmt(m.ty)}"
        ");"
    )
    has_stroke = shape.stroke_width is not None and shape.stroke_color is not None
    lines.append(f'ctx.fillStyle = "{_css(shape.fill)}";')
    if has_stroke:
        lines.append(f'ctx.strokeStyle = "{_css(shape.stroke_color)}";')
        lines.append(f"ctx.lineWidth = {_fmt(shape.stroke_width)};")
    sx, sy = _apply(m, *shape.outline[0].control)
    lines.append("ctx.beginPath();")
    lines.append(f"ctx.moveTo({_fmt(sx)}, {_fmt(sy)});")
    for edge in shape.outline:
        cx, cy = _apply(m, *edge.control)
        ex, ey = _apply(m, *edge.end)
        lines.append(
            f"ctx.quadraticCurveTo({_fmt(cx)}, {_fmt(cy)}, {_fmt(ex)}, {_fmt(ey)});"
        )
    lines.append("ctx.closePath();")
    lines.append("ctx.fill();")
    if has_stroke:
        lines.append("ctx.stroke();")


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


def export_bundle(doc: Document) -> str:
    """Render a Document to a standalone, byte-deterministic HTML bundle."""
    lines: List[str] = []
    lines.append("<!DOCTYPE html>")
    lines.append("<html>")
    lines.append("<head>")
    lines.append('<meta charset="utf-8">')
    lines.append("<title>flashx scene bundle</title>")
    lines.append("<style>body { margin: 0; }</style>")
    lines.append("</head>")
    lines.append("<body>")
    lines.append(
        f'<canvas id="stage" width="{doc.stage_width}" '
        f'height="{doc.stage_height}"></canvas>'
    )
    lines.append("<script>")
    lines.append("(function() {")
    lines.append('var ctx = document.getElementById("stage").getContext("2d");')
    bg = doc.background_color
    lines.append(f'ctx.fillStyle = "{_css(bg)}";')
    lines.append(
        f"ctx.fillRect(0, 0, {doc.stage_width}, {doc.stage_height});"
    )
    scene = doc.scene
    for layer in scene.layers:
        for depth in layer.ordered_depths():
            _emit_instance(
                lines, layer.slots[depth], TransformMatrix.identity(), scene.library, ()
            )
    lines.append("})();")
    lines.append("</script>")
    lines.append("</body>")
    lines.append("</html>")
    return "\n".join(lines) + "\n"
