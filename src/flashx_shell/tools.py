"""flashx_shell.tools — drawing toolbar model (rung006).

PURE PYTHON: no gi import anywhere in this module, so the tool MODEL
stays headless-testable independent of any UI toolkit. Per the UI_SPEC
Tools panel (docs/UI_SPEC.md, TOOLS PANEL section) the core tool roster
is selection, rectangle, oval, line, pencil, brush in that panel order.

Drag model: begin_drag opens a DragState at (x0, y0), update_drag feeds
move samples, end_drag closes the gesture. end_drag returns the
PlacedInstance to display-list the built shape: the IR has no inline-
shape placement, so the constructed Shape is carried on
DragState.shape and the caller registers it in the scene library under
the returned symbol_name before placing the instance.

Geometry law (IR): shape outlines are QuadraticEdge-only (flashx_ir has
no straight-edge type), so every straight segment is a quadratic whose
control equals the segment start (zero curvature).

Oval approximation law: the ellipse is four quadratic arcs, one per
quadrant, control points at the rect corners (the tangent-intersection
points). Sampled at t=0.5 an arc passes through (0.75*rx, 0.75*ry) from
the centre — radial factor sqrt(2*0.75**2) = 1.06066, i.e. a peak
deviation of ~6.07% of the radial distance at each quadrant midpoint,
exactly zero at the four axis points. Test tolerance: <= 0.07 *
max(rx, ry) px.

Determinism law: no random, no time, no non-stdlib floats. Brush
"speed" is GEOMETRIC — the mean accepted segment length — not temporal,
bucketed into 3 deterministic stroke widths.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from flashx_ir.model import Color, PlacedInstance, QuadraticEdge, Shape, TransformMatrix

__all__ = [
    "BRUSH_VERY_FAST_LEN",
    "BRUSH_WIDTHS",
    "DEFAULT_STROKE_COLOR",
    "DEFAULT_STROKE_WIDTH",
    "DragState",
    "DRAG_TOOLS",
    "MIN_SEGMENT_LEN",
    "TOOLS",
    "TRANSPARENT_FILL",
    "begin_drag",
    "end_drag",
    "options_for",
    "update_drag",
]

# UI_SPEC Tools panel section order.
TOOLS = ("selection", "rectangle", "oval", "line", "pencil", "brush")
# rung014: the drawing (drag-gesture) tools — the roster minus the
# selection tool, which hits-tests instead of constructing shapes.
DRAG_TOOLS = tuple(t for t in TOOLS if t != "selection")

# Per-tool options row model: (name, kind, default). The Options section
# swaps content per tool (UI_SPEC tool-selection grammar, item 2).
_OPTIONS = {
    "selection": (),
    "rectangle": (("fill", "toggle", True), ("stroke", "toggle", True)),
    "oval": (("fill", "toggle", True), ("stroke", "toggle", True)),
    "line": (("stroke", "toggle", True), ("width", "number", 1.0)),
    "pencil": (("width", "number", 2.0),),
    "brush": (("width", "number", 4.0),),
}

# Current fill/stroke defaults (UI_SPEC pins no default color values, so
# the model fixes documented constants: black fill, black 1px stroke).
DEFAULT_FILL = Color(r=0, g=0, b=0, a=255)
DEFAULT_STROKE_COLOR = Color(r=0, g=0, b=0, a=255)
DEFAULT_STROKE_WIDTH = 1.0
TRANSPARENT_FILL = Color(r=0, g=0, b=0, a=0)

# Pencil/brush freehand determinism: a move shorter than this is a
# sub-threshold wiggle and is dropped from the polyline.
MIN_SEGMENT_LEN = 2.0
# Brush width buckets on the mean accepted segment length:
#   mean <  BRUSH_FAST_LEN       -> BRUSH_WIDTHS[0]
#   mean <  BRUSH_VERY_FAST_LEN  -> BRUSH_WIDTHS[1]
#   mean >= BRUSH_VERY_FAST_LEN  -> BRUSH_WIDTHS[2]
BRUSH_FAST_LEN = 4.0
BRUSH_VERY_FAST_LEN = 10.0
BRUSH_WIDTHS = (2.0, 4.0, 8.0)

# Freehand (sampled-drag) tools.
_FREEHAND_TOOLS = ("pencil", "brush")


def options_for(tool: str) -> tuple:
    """Option rows for a tool: [(name, kind, default), ...]."""
    if tool not in TOOLS:
        raise ValueError(f"unknown tool: {tool!r}")
    return _OPTIONS[tool]


def _pt(x: float, y: float) -> Tuple[float, float]:
    return (float(x), float(y))


@dataclass
class DragState:
    """In-flight drag gesture for one drawing tool.

    samples  — every raw move point fed to update_drag (audit trail)
    anchor   — last point ACCEPTED into the freehand polyline
    segments — accepted polyline segments (freehand tools only)
    cur      — latest move point (shape tools: the live drag endpoint)
    shape    — the constructed Shape, set by end_drag
    """

    tool: str
    x0: float
    y0: float
    cur: Tuple[float, float]
    samples: List[Tuple[float, float]] = field(default_factory=list)
    segments: List[Tuple[Tuple[float, float], Tuple[float, float]]] = field(
        default_factory=list
    )
    anchor: Tuple[float, float] = (0.0, 0.0)
    shape: Optional[Shape] = None


def begin_drag(tool: str, x0: float, y0: float) -> DragState:
    """Open a drag gesture for a registered tool at (x0, y0)."""
    if tool not in TOOLS:
        raise ValueError(f"unknown tool: {tool!r}")
    start = _pt(x0, y0)
    return DragState(
        tool=tool,
        x0=start[0],
        y0=start[1],
        cur=start,
        anchor=start,
        samples=[start],
    )


def update_drag(state: DragState, x1: float, y1: float) -> DragState:
    """Feed one move sample; returns the state for chaining.

    Freehand tools accept the point into the polyline only when it is at
    least MIN_SEGMENT_LEN from the anchor (deterministic decimation).
    Shape tools just move the live endpoint — the last update wins.
    """
    if not isinstance(state, DragState):
        raise TypeError("update_drag expects a DragState from begin_drag")
    p = _pt(x1, y1)
    state.samples.append(p)
    state.cur = p
    if state.tool in _FREEHAND_TOOLS:
        ax, ay = state.anchor
        if math.hypot(p[0] - ax, p[1] - ay) >= MIN_SEGMENT_LEN:
            state.segments.append((state.anchor, p))
            state.anchor = p
    return state


def _straight(x0: float, y0: float, x1: float, y1: float) -> QuadraticEdge:
    """A straight segment as a zero-curvature QuadraticEdge (IR law)."""
    return QuadraticEdge(control=(x0, y0), end=(x1, y1))


def _width_default(tool: str) -> float:
    for name, _kind, default in _OPTIONS[tool]:
        if name == "width":
            return default
    return DEFAULT_STROKE_WIDTH


def _brush_width(segments) -> float:
    """3 deterministic width buckets on the mean accepted segment length."""
    if not segments:
        return BRUSH_WIDTHS[0]
    mean = sum(
        math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in segments
    ) / len(segments)
    if mean < BRUSH_FAST_LEN:
        return BRUSH_WIDTHS[0]
    if mean < BRUSH_VERY_FAST_LEN:
        return BRUSH_WIDTHS[1]
    return BRUSH_WIDTHS[2]


def _rect_shape(state: DragState) -> Shape:
    x0, x1 = sorted((state.x0, state.cur[0]))
    y0, y1 = sorted((state.y0, state.cur[1]))
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    return Shape(
        fill=DEFAULT_FILL,
        outline=[_straight(*corners[i], *corners[i + 1]) for i in range(4)],
        stroke_width=DEFAULT_STROKE_WIDTH,
        stroke_color=DEFAULT_STROKE_COLOR,
    )


def _oval_shape(state: DragState) -> Shape:
    x0, x1 = sorted((state.x0, state.cur[0]))
    y0, y1 = sorted((state.y0, state.cur[1]))
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    rx, ry = (x1 - x0) / 2.0, (y1 - y0) / 2.0
    # 4 quadratic arcs, clockwise from the right axis point; control at
    # each rect corner (tangent intersection). See module docstring for
    # the measured tolerance (~6.07% of the radial distance, peak at the
    # quadrant midpoints).
    arcs = [
        ((cx + rx, cy), (cx + rx, cy + ry), (cx, cy + ry)),
        ((cx, cy + ry), (cx - rx, cy + ry), (cx - rx, cy)),
        ((cx - rx, cy), (cx - rx, cy - ry), (cx, cy - ry)),
        ((cx, cy - ry), (cx + rx, cy - ry), (cx + rx, cy)),
    ]
    return Shape(
        fill=DEFAULT_FILL,
        outline=[QuadraticEdge(control=c, end=e) for _s, c, e in arcs],
        stroke_width=DEFAULT_STROKE_WIDTH,
        stroke_color=DEFAULT_STROKE_COLOR,
    )


def _line_shape(state: DragState) -> Shape:
    return Shape(
        fill=TRANSPARENT_FILL,
        outline=[_straight(state.x0, state.y0, *state.cur)],
        stroke_width=_width_default("line"),
        stroke_color=DEFAULT_STROKE_COLOR,
    )


def _freehand_shape(state: DragState) -> Shape:
    outline = [_straight(*a, *b) for a, b in state.segments]
    if state.tool == "brush":
        width = _brush_width(state.segments)
    else:
        width = _width_default("pencil")
    return Shape(
        fill=TRANSPARENT_FILL,
        outline=outline,
        stroke_width=width,
        stroke_color=DEFAULT_STROKE_COLOR,
    )


def end_drag(state: DragState) -> PlacedInstance:
    """Close the gesture: build the IR Shape and return its placement.

    Returns the PlacedInstance for the display list (identity transform,
    depth 0; the caller assigns the real layer/depth on registration).
    The constructed Shape is carried on state.shape for the caller to
    register as a library symbol under the returned symbol_name.
    """
    if not isinstance(state, DragState):
        raise TypeError("end_drag expects a DragState from begin_drag")
    if state.tool == "selection":
        raise ValueError("selection tool does not construct shapes")
    builders = {
        "rectangle": _rect_shape,
        "oval": _oval_shape,
        "line": _line_shape,
        "pencil": _freehand_shape,
        "brush": _freehand_shape,
    }
    state.shape = builders[state.tool](state)
    return PlacedInstance(
        symbol_name=state.tool,
        transform=TransformMatrix.identity(),
        depth=0,
    )
