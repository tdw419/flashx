"""flashx_shell.properties — per-type Properties field sets (rung005).

PURE PYTHON: no gi import anywhere in this module. Field sets per the
UI_SPEC Properties inspector grammar (layer 1, selection-dependent):

- Shape instance:        fill / stroke / stroke-width
- PlacedInstance (symbol): x / y / width / height (from the stage bbox)
- document-level (no selection): stage size + frame rate + background

Field VALUES derive from the IR only — no invented state, no defaults
that are not already document/IR values. Colors use the shared #rrggbb
hex convention (flashx_ir.export_svg._hex); geometry floats use the
shared fixed formatting (flashx_ir.export_svg._fmt).
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from flashx_ir.model import (
    Document,
    PlacedInstance,
    Shape,
    TransformMatrix,
)
from flashx_shell.selection import placed_bbox

__all__ = ["fields_for"]

Field = Tuple[str, str, object]


def _apply(m: TransformMatrix, x: float, y: float) -> Tuple[float, float]:
    """Apply [a c tx; b d ty] to (x, y) (export_svg convention)."""
    return (m.a * x + m.c * y + m.tx, m.b * x + m.d * y + m.ty)


def _hex(c) -> str:
    """#rrggbb (same convention as flashx_ir.export_svg._hex)."""
    return f"#{c.r:02x}{c.g:02x}{c.b:02x}"


def fields_for(
    instance: Optional[object], doc: Optional[Document] = None
) -> List[Field]:
    """Field set for the current selection target, in fixed display order.

    - instance is a Shape: fill / stroke / stroke-width (stroke fields
      are None when the IR has no stroke).
    - instance is a PlacedInstance: x / y / width / height from its
      symbol's stage bbox; `doc` is required for the library lookup.
    - instance is None or a Document: the document-level set —
      stage-width / stage-height / frame-rate / background.
    """
    if instance is None or isinstance(instance, Document):
        if doc is None and isinstance(instance, Document):
            doc = instance
        if doc is None:
            raise TypeError(
                "fields_for(None) requires a Document for the document-level set"
            )
        return [
            ("stage-width", "number", doc.stage_width),
            ("stage-height", "number", doc.stage_height),
            ("frame-rate", "number", doc.frame_rate),
            ("background", "color", _hex(doc.background_color)),
        ]
    if isinstance(instance, Shape):
        return [
            ("fill", "color", _hex(instance.fill)),
            (
                "stroke",
                "color",
                _hex(instance.stroke_color)
                if instance.stroke_color is not None
                else None,
            ),
            ("stroke-width", "number", instance.stroke_width),
        ]
    if isinstance(instance, PlacedInstance):
        if doc is None:
            raise TypeError(
                "fields_for(PlacedInstance) requires the Document for "
                "symbol bbox lookup"
            )
        x0, y0, x1, y1 = placed_bbox(doc, instance)
        return [
            # rung016: the rung013 naming-contract carrier becomes an
            # editable field (prefix__TEXT__action names authored from the
            # shell UI). Unnamed instances read as "" (absent IR value).
            ("name", "text", instance.name if instance.name is not None else ""),
            ("x", "number", x0),
            ("y", "number", y0),
            ("width", "number", x1 - x0),
            ("height", "number", y1 - y0),
        ]
    raise TypeError(
        f"fields_for: unsupported selection target {type(instance).__name__}"
    )
