"""flashx_shell.tween — tween span interpolation (rung008, model-only).

PURE PYTHON: no gi import anywhere in this module. Implements Flash MX
tween semantics over the flashx_ir document model:

- A motion tween span interpolates the instance transform matrix
  components (a, b, c, d, tx, ty) and alpha between the placement at
  the span's start keyframe and the placement at its end keyframe,
  paired by depth slot.
- A shape tween span interpolates shape geometry: outline point counts
  must MATCH for interpolation — quadratic edges interpolate control
  and end points PAIRWISE (edge i of the start outline with edge i of
  the end outline). Mismatched outlines refuse to interpolate and the
  START shape geometry renders unchanged until the end keyframe.
  Fill/stroke come from the start keyframe (no color tweening).
- Easing: linear by default; ease(t, kind) with the quadratic pair
  ease_in (t*t) and ease_out (t*(2-t)). Deterministic formulas shared
  verbatim with the emitted page script (surface.py fxEase).

Frame conventions match flashx_shell.timeline: public frames are
1-BASED (frame 1 = IR index 0). interpolate() accepts frames from the
span start through the end keyframe (inclusive: the end frame maps to
t=1); snapshots_at maps an arbitrary frame through the span when one
covers it and otherwise applies the rung007 scrub rules (nearest
keyframe at or before the playhead holds; blank or missing keyframes
yield an empty snapshot; invisible layers contribute nothing; locked
layers still render).

All interpolated values stay raw floats; every emission path formats
them through the shared _fmt convention (surface.py / export_svg.py:
2 decimals, trailing zeros stripped) before they reach bytes — the
golden equivalence test asserts Python and JS agree after that
rounding.
"""

from __future__ import annotations

from flashx_ir import (
    Document,
    Keyframe,
    PlacedInstance,
    QuadraticEdge,
    Shape,
    Timeline,
    TransformMatrix,
    TweenSpan,
)

__all__ = [
    "ease",
    "interpolate",
    "snapshots_at",
]

EASING_FORMULAS = {
    "linear": lambda t: t,
    "ease_in": lambda t: t * t,
    "ease_out": lambda t: t * (2.0 - t),
}


def ease(t: float, kind: str = "linear") -> float:
    """Easing hook: eased progress for raw progress t (clamped to [0,1]).

    linear -> t; ease_in -> t*t; ease_out -> t*(2-t). Deterministic
    formulas, identical to the emitted fxEase in surface.py.
    """
    if kind not in EASING_FORMULAS:
        raise ValueError(
            f"easing must be one of {tuple(EASING_FORMULAS)}, got {kind!r}"
        )
    if not isinstance(t, (int, float)) or isinstance(t, bool):
        raise TypeError(f"t must be a real number, got {t!r}")
    tc = min(1.0, max(0.0, float(t)))
    return EASING_FORMULAS[kind](tc)


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _kf_at(timeline: Timeline, index: int) -> Keyframe:
    for kf in timeline.keyframes:
        if kf.index == index:
            return kf
    raise ValueError(f"timeline has no keyframe at index {index}")


def _raw_t(timeline: Timeline, span: TweenSpan, frame: int) -> float:
    """Raw progress of `frame` (1-based) across the span, clamped to [0,1]."""
    if not isinstance(frame, int) or isinstance(frame, bool) or frame < 1:
        raise ValueError(f"frame must be a positive 1-based int, got {frame!r}")
    idx0 = frame - 1
    if idx0 < span.start_index:
        raise ValueError(
            f"frame {frame} is before the span start (keyframe index {span.start_index})"
        )
    clamped = min(idx0, span.end_index)
    return (clamped - span.start_index) / (span.end_index - span.start_index)


def interpolate(timeline: Timeline, span: TweenSpan, frame: int) -> list:
    """Rendered content of a tween span at 1-based `frame`.

    motion -> [PlacedInstance] (one per depth paired between the start
    and end keyframes, ascending depth; matrix components + alpha
    lerped at the eased progress). shape -> [Shape] (edge counts equal:
    pairwise-lerped outline points; mismatched outlines refuse to
    interpolate and the start shape geometry is returned unchanged).
    """
    t = ease(_raw_t(timeline, span, frame), span.easing)
    start_kf = _kf_at(timeline, span.start_index)
    end_kf = _kf_at(timeline, span.end_index)
    if span.kind == "motion":
        end_by_depth = {p.depth: p for p in end_kf.placements}
        out = []
        for p0 in sorted(start_kf.placements, key=lambda p: p.depth):
            p1 = end_by_depth.get(p0.depth)
            if p1 is None:
                continue
            out.append(
                PlacedInstance(
                    symbol_name=p0.symbol_name,
                    transform=TransformMatrix(
                        a=_lerp(p0.transform.a, p1.transform.a, t),
                        b=_lerp(p0.transform.b, p1.transform.b, t),
                        c=_lerp(p0.transform.c, p1.transform.c, t),
                        d=_lerp(p0.transform.d, p1.transform.d, t),
                        tx=_lerp(p0.transform.tx, p1.transform.tx, t),
                        ty=_lerp(p0.transform.ty, p1.transform.ty, t),
                    ),
                    depth=p0.depth,
                    alpha=_lerp(p0.alpha, p1.alpha, t),
                )
            )
        return out
    # shape tween: pairwise edge lerp; mismatch refuses to interpolate
    out = []
    for s0, s1 in zip(start_kf.shapes, end_kf.shapes):
        if len(s0.outline) == len(s1.outline):
            lerped = [
                QuadraticEdge(
                    control=(
                        _lerp(e0.control[0], e1.control[0], t),
                        _lerp(e0.control[1], e1.control[1], t),
                    ),
                    end=(
                        _lerp(e0.end[0], e1.end[0], t),
                        _lerp(e0.end[1], e1.end[1], t),
                    ),
                )
                for e0, e1 in zip(s0.outline, s1.outline)
            ]
            out.append(
                Shape(
                    fill=s0.fill,
                    outline=lerped,
                    stroke_width=s0.stroke_width,
                    stroke_color=s0.stroke_color,
                )
            )
        else:
            # mismatch refusal: render the start shape geometry unchanged
            out.append(
                Shape(
                    fill=s0.fill,
                    outline=[
                        QuadraticEdge(control=e.control, end=e.end) for e in s0.outline
                    ],
                    stroke_width=s0.stroke_width,
                    stroke_color=s0.stroke_color,
                )
            )
    return out


def _span_at(timeline: Timeline, index0: int) -> TweenSpan | None:
    """The span covering IR index0 (start <= index0 < end), if any."""
    span = None
    for s in timeline.spans:
        if s.start_index <= index0 < s.end_index:
            span = s
    return span


def snapshots_at(doc: Document, frame: int) -> dict:
    """Full document state at 1-based `frame`: {layer_name: [instances]}.

    Every layer's rendered content (PlacedInstance and Shape objects):
    frames covered by a tween span render through interpolate; all other
    frames apply the rung007 scrub rules (nearest keyframe at or before
    the playhead holds; blank or missing keyframes yield an empty
    snapshot). Invisible (eye-off) layers contribute nothing; locked
    layers still render. Layer order matches doc.scene.layers
    (bottom-to-top); content order is deterministic.
    """
    if not isinstance(frame, int) or isinstance(frame, bool) or frame < 1:
        raise ValueError(f"frame must be a positive 1-based int, got {frame!r}")
    index0 = frame - 1
    snapshot: dict = {}
    for layer in doc.scene.layers:
        if not layer.visible:
            snapshot[layer.name] = []
            continue
        tl = layer.timeline
        span = _span_at(tl, index0)
        if span is not None:
            snapshot[layer.name] = interpolate(tl, span, frame)
            continue
        held = [k for k in tl.keyframes if k.index <= index0]
        if not held:
            snapshot[layer.name] = []
            continue
        kf = max(held, key=lambda k: k.index)
        snapshot[layer.name] = (
            sorted(kf.placements, key=lambda p: p.depth) + list(kf.shapes)
        )
    return snapshot
