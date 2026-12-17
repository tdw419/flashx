"""flashx_ir — canonical internal IR document model (rung001).

Re-exports the model classes; see model.py and docs/UI_SPEC.md section 6.
"""

from flashx_ir.model import (
    Color,
    Document,
    Keyframe,
    Layer,
    LibrarySymbol,
    PlacedInstance,
    Point,
    QuadraticEdge,
    Scene,
    Shape,
    Timeline,
    TransformMatrix,
    TweenSpan,
)

__all__ = [
    "Color",
    "Point",
    "TransformMatrix",
    "QuadraticEdge",
    "Shape",
    "PlacedInstance",
    "Layer",
    "Keyframe",
    "TweenSpan",
    "Timeline",
    "LibrarySymbol",
    "Scene",
    "Document",
]
