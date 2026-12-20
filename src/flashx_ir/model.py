"""flashx_ir — canonical internal IR document model.

Aligned with docs/UI_SPEC.md section 6 (INTERNAL IR REQUIREMENT):
Flash authoring semantics from day one — quadratic Bezier edges,
display-list depth slots, library symbols with nested timelines,
keyframe/tween spans.

Stdlib only. JSON output is deterministic: sorted keys, no NaN,
no timestamps.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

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


def _dumps(obj) -> str:
    """Deterministic JSON: sorted keys, compact, ASCII, no NaN."""
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def _check_finite(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a real number, got {value!r}")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return float(value)


# ----------------------------------------------------------------------
# Primitives
# ----------------------------------------------------------------------
@dataclass
class Color:
    """RGBA color, channels 0-255."""

    r: int
    g: int
    b: int
    a: int = 255

    def __post_init__(self):
        for ch in ("r", "g", "b", "a"):
            v = getattr(self, ch)
            if not isinstance(v, int) or isinstance(v, bool):
                raise TypeError(f"Color.{ch} must be int, got {v!r}")
            if not 0 <= v <= 255:
                raise ValueError(f"Color.{ch} out of range 0-255: {v}")

    def to_dict(self) -> dict:
        return {"r": self.r, "g": self.g, "b": self.b, "a": self.a}

    @classmethod
    def from_dict(cls, d: dict) -> "Color":
        return cls(r=d["r"], g=d["g"], b=d["b"], a=d["a"])

    def to_json(self) -> str:
        return _dumps(self.to_dict())

    @classmethod
    def from_json(cls, s: str) -> "Color":
        return cls.from_dict(json.loads(s))


@dataclass
class Point:
    """2D point, finite float coordinates."""

    x: float
    y: float

    def __post_init__(self):
        self.x = _check_finite("Point.x", self.x)
        self.y = _check_finite("Point.y", self.y)

    def to_dict(self) -> dict:
        return {"x": self.x, "y": self.y}

    @classmethod
    def from_dict(cls, d: dict) -> "Point":
        return cls(x=d["x"], y=d["y"])


@dataclass
class TransformMatrix:
    """2x3 affine transform matrix: [a c tx; b d ty]."""

    a: float
    b: float
    c: float
    d: float
    tx: float
    ty: float

    def __post_init__(self):
        for ch in ("a", "b", "c", "d", "tx", "ty"):
            setattr(self, ch, _check_finite(f"TransformMatrix.{ch}", getattr(self, ch)))

    @classmethod
    def identity(cls) -> "TransformMatrix":
        return cls(a=1.0, b=0.0, c=0.0, d=1.0, tx=0.0, ty=0.0)

    def to_dict(self) -> dict:
        return {
            "a": self.a, "b": self.b, "c": self.c,
            "d": self.d, "tx": self.tx, "ty": self.ty,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "TransformMatrix":
        return cls(a=d["a"], b=d["b"], c=d["c"], d=d["d"], tx=d["tx"], ty=d["ty"])

    def to_json(self) -> str:
        return _dumps(self.to_dict())

    @classmethod
    def from_json(cls, s: str) -> "TransformMatrix":
        return cls.from_dict(json.loads(s))


@dataclass
class QuadraticEdge:
    """Quadratic Bezier segment: one control point + one end point.

    Composable into shape outlines: a consecutive edge's control point
    conventionally starts where the previous edge ends.
    """

    control: Tuple[float, float]
    end: Tuple[float, float]

    def __post_init__(self):
        if len(self.control) != 2 or len(self.end) != 2:
            raise ValueError("QuadraticEdge points must be (x, y) pairs")
        cx, cy = self.control
        ex, ey = self.end
        self.control = (float(cx), float(cy))
        self.end = (float(ex), float(ey))
        for name, pt in (("control", self.control), ("end", self.end)):
            for i, v in enumerate(pt):
                if not math.isfinite(v):
                    raise ValueError(f"QuadraticEdge.{name}[{i}] not finite: {v!r}")

    def to_dict(self) -> dict:
        return {
            "control": {"x": self.control[0], "y": self.control[1]},
            "end": {"x": self.end[0], "y": self.end[1]},
        }

    @classmethod
    def from_dict(cls, d: dict) -> "QuadraticEdge":
        return cls(
            control=(d["control"]["x"], d["control"]["y"]),
            end=(d["end"]["x"], d["end"]["y"]),
        )

    def to_json(self) -> str:
        return _dumps(self.to_dict())

    @classmethod
    def from_json(cls, s: str) -> "QuadraticEdge":
        return cls.from_dict(json.loads(s))


# ----------------------------------------------------------------------
# Shape
# ----------------------------------------------------------------------
@dataclass
class Shape:
    """Filled/stroked shape with an outline of QuadraticEdges."""

    fill: Color
    outline: List[QuadraticEdge]
    stroke_width: Optional[float] = None
    stroke_color: Optional[Color] = None

    def __post_init__(self):
        if not isinstance(self.fill, Color):
            raise TypeError("Shape.fill must be a Color")
        if self.stroke_width is not None:
            self.stroke_width = _check_finite("Shape.stroke_width", self.stroke_width)
            if self.stroke_width < 0:
                raise ValueError("Shape.stroke_width must be >= 0")
        if self.stroke_color is not None and not isinstance(self.stroke_color, Color):
            raise TypeError("Shape.stroke_color must be a Color or None")
        fixed_outline = []
        for e in self.outline:
            if not isinstance(e, QuadraticEdge):
                e = QuadraticEdge(control=e[0], end=e[1])
            fixed_outline.append(e)
        self.outline = fixed_outline

    def to_dict(self) -> dict:
        d: dict = {"fill": self.fill.to_dict(), "outline": [e.to_dict() for e in self.outline]}
        if self.stroke_width is not None:
            d["stroke_width"] = self.stroke_width
        if self.stroke_color is not None:
            d["stroke_color"] = self.stroke_color.to_dict()
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Shape":
        return cls(
            fill=Color.from_dict(d["fill"]),
            outline=[QuadraticEdge.from_dict(e) for e in d["outline"]],
            stroke_width=d.get("stroke_width"),
            stroke_color=Color.from_dict(d["stroke_color"]) if d.get("stroke_color") is not None else None,
        )

    def to_json(self) -> str:
        return _dumps(self.to_dict())

    @classmethod
    def from_json(cls, s: str) -> "Shape":
        return cls.from_dict(json.loads(s))


# ----------------------------------------------------------------------
# Display list
# ----------------------------------------------------------------------
@dataclass
class PlacedInstance:
    """A symbol instance placed on the display list."""

    symbol_name: str
    transform: TransformMatrix
    depth: int
    alpha: float = 255.0
    # rung013: author->compiler naming-contract carrier
    # (prefix__TEXT__action); None = unnamed (omitted from to_dict —
    # golden-master zero-churn).
    name: Optional[str] = None
    # rung018: optional widget color (authoring SDK pass-through);
    # None = uncolored (omitted from to_dict — golden-master
    # zero-churn, the exact PlacedInstance.name idiom). Wire format is
    # PINNED: ["color", [r, g, b]] ints 0-255 in the pixel_page spec;
    # Shape.fill is deliberately NOT used (mandatory on every Shape —
    # would break byte-parity of hand-built docs vs the SWF route).
    color: Optional[Color] = None

    def __post_init__(self):
        if not isinstance(self.symbol_name, str) or not self.symbol_name:
            raise ValueError("PlacedInstance.symbol_name must be a non-empty str")
        if not isinstance(self.transform, TransformMatrix):
            raise TypeError("PlacedInstance.transform must be a TransformMatrix")
        if not isinstance(self.depth, int) or isinstance(self.depth, bool):
            raise TypeError("PlacedInstance.depth must be int")
        # rung008: per-instance opacity, tweenable by motion spans
        # (0 = fully transparent, 255 = opaque, same scale as Color.a).
        self.alpha = _check_finite("PlacedInstance.alpha", self.alpha)
        if not 0.0 <= self.alpha <= 255.0:
            raise ValueError(f"PlacedInstance.alpha must be in 0-255, got {self.alpha!r}")
        if self.name is not None and (not isinstance(self.name, str) or not self.name):
            raise ValueError(
                f"PlacedInstance.name must be a non-empty str or None, got {self.name!r}"
            )
        if self.color is not None and not isinstance(self.color, Color):
            raise TypeError("PlacedInstance.color must be a Color or None")

    def to_dict(self) -> dict:
        d: dict = {
            "symbol_name": self.symbol_name,
            "transform": self.transform.to_dict(),
            "depth": self.depth,
            "alpha": self.alpha,
        }
        # rung013 golden-master zero-churn: omit "name" when None
        # (matching the from_dict d.get(...) idiom used for alpha).
        if self.name is not None:
            d["name"] = self.name
        # rung018 zero-churn: omit "color" when None; PINNED wire
        # format [r, g, b] ints 0-255.
        if self.color is not None:
            d["color"] = [self.color.r, self.color.g, self.color.b]
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "PlacedInstance":
        color = None
        if d.get("color") is not None:
            r, g, b = d["color"]
            color = Color(r=r, g=g, b=b, a=255)
        return cls(
            symbol_name=d["symbol_name"],
            transform=TransformMatrix.from_dict(d["transform"]),
            depth=d["depth"],
            alpha=d.get("alpha", 255.0),
            name=d.get("name"),
            color=color,
        )

    def to_json(self) -> str:
        return _dumps(self.to_dict())

    @classmethod
    def from_json(cls, s: str) -> "PlacedInstance":
        return cls.from_dict(json.loads(s))


@dataclass
class Layer:
    """Ordered display-list depth slots + per-layer timeline and gates.

    rung007 IR extension: a Layer owns its own Timeline (frames and
    keyframes live per layer, Flash MX semantics) plus the timeline
    header gate flags — visible (eye column, render gate) and locked
    (lock column, edit gate). Layers list order in Scene is
    bottom-to-top; a newly added layer goes above (appended last).
    """

    name: str
    slots: Dict[int, PlacedInstance] = field(default_factory=dict)
    timeline: "Timeline" = field(default_factory=lambda: Timeline(frame_count=1))
    visible: bool = True
    locked: bool = False

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name:
            raise ValueError("Layer.name must be a non-empty str")
        if not isinstance(self.timeline, Timeline):
            raise TypeError("Layer.timeline must be a Timeline")
        if not isinstance(self.visible, bool):
            raise TypeError("Layer.visible must be bool")
        if not isinstance(self.locked, bool):
            raise TypeError("Layer.locked must be bool")

    def place(self, instance: PlacedInstance) -> None:
        """Place an instance at its depth slot; duplicate depth is rejected."""
        if not isinstance(instance, PlacedInstance):
            raise TypeError("Layer.place expects a PlacedInstance")
        if instance.depth in self.slots:
            raise ValueError(f"depth {instance.depth} already occupied on layer {self.name!r}")
        self.slots[instance.depth] = instance

    def ordered_depths(self) -> List[int]:
        return sorted(self.slots.keys())

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "slots": {str(d): self.slots[d].to_dict() for d in sorted(self.slots)},
            "timeline": self.timeline.to_dict(),
            "visible": self.visible,
            "locked": self.locked,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Layer":
        return cls(
            name=d["name"],
            slots={int(k): PlacedInstance.from_dict(v) for k, v in d["slots"].items()},
            timeline=(
                Timeline.from_dict(d["timeline"])
                if "timeline" in d
                else Timeline(frame_count=1)
            ),
            visible=d.get("visible", True),
            locked=d.get("locked", False),
        )

    def to_json(self) -> str:
        return _dumps(self.to_dict())

    @classmethod
    def from_json(cls, s: str) -> "Layer":
        return cls.from_dict(json.loads(s))


# ----------------------------------------------------------------------
# Timeline
# ----------------------------------------------------------------------
TWEEN_KINDS = ("motion", "shape")
# rung008: easing curves for tween spans. Deterministic formulas:
# linear t; ease_in t*t (quadratic ease-in); ease_out t*(2-t) (quadratic
# ease-out). Shared with flashx_shell.tween.ease and the emitted page
# script (fxEase) — same formula, same rounding on both sides.
EASING_KINDS = ("linear", "ease_in", "ease_out")


@dataclass
class Keyframe:
    """Content at a frame index."""

    index: int
    placements: List[PlacedInstance] = field(default_factory=list)
    shapes: List[Shape] = field(default_factory=list)
    blank: bool = False

    def __post_init__(self):
        if not isinstance(self.index, int) or isinstance(self.index, bool):
            raise TypeError("Keyframe.index must be int")
        if self.index < 0:
            raise ValueError("Keyframe.index must be >= 0")
        if not isinstance(self.blank, bool):
            raise TypeError("Keyframe.blank must be bool")
        self.placements = [
            p if isinstance(p, PlacedInstance) else PlacedInstance(**p)
            for p in self.placements
        ]
        self.shapes = [s if isinstance(s, Shape) else Shape(**s) for s in self.shapes]

    def to_dict(self) -> dict:
        return {
            "index": self.index,
            "placements": [p.to_dict() for p in self.placements],
            "shapes": [s.to_dict() for s in self.shapes],
            "blank": self.blank,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Keyframe":
        return cls(
            index=d["index"],
            placements=[PlacedInstance.from_dict(p) for p in d.get("placements", [])],
            shapes=[Shape.from_dict(s) for s in d.get("shapes", [])],
            blank=d.get("blank", False),
        )

    def to_json(self) -> str:
        return _dumps(self.to_dict())

    @classmethod
    def from_json(cls, s: str) -> "Keyframe":
        return cls.from_dict(json.loads(s))


@dataclass
class TweenSpan:
    """Motion or shape tween between two keyframes (by frame index)."""

    kind: str
    start_index: int
    end_index: int
    easing: str = "linear"

    def __post_init__(self):
        if self.kind not in TWEEN_KINDS:
            raise ValueError(f"TweenSpan.kind must be one of {TWEEN_KINDS}, got {self.kind!r}")
        if self.easing not in EASING_KINDS:
            raise ValueError(
                f"TweenSpan.easing must be one of {EASING_KINDS}, got {self.easing!r}"
            )
        for name in ("start_index", "end_index"):
            v = getattr(self, name)
            if not isinstance(v, int) or isinstance(v, bool):
                raise TypeError(f"TweenSpan.{name} must be int")
        if self.start_index >= self.end_index:
            raise ValueError("TweenSpan.start_index must be < end_index")

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "start_index": self.start_index,
            "end_index": self.end_index,
            "easing": self.easing,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "TweenSpan":
        return cls(
            kind=d["kind"],
            start_index=d["start_index"],
            end_index=d["end_index"],
            easing=d.get("easing", "linear"),
        )

    def to_json(self) -> str:
        return _dumps(self.to_dict())

    @classmethod
    def from_json(cls, s: str) -> "TweenSpan":
        return cls.from_dict(json.loads(s))


@dataclass
class Timeline:
    """Ordered frame sequence: keyframes at indices + tween spans."""

    frame_count: int
    keyframes: List[Keyframe] = field(default_factory=list)
    spans: List[TweenSpan] = field(default_factory=list)

    def __post_init__(self):
        if not isinstance(self.frame_count, int) or isinstance(self.frame_count, bool):
            raise TypeError("Timeline.frame_count must be int")
        if self.frame_count < 1:
            raise ValueError("Timeline.frame_count must be >= 1")
        self.keyframes = [k if isinstance(k, Keyframe) else Keyframe(**k) for k in self.keyframes]
        self.spans = [t if isinstance(t, TweenSpan) else TweenSpan(**t) for t in self.spans]
        indices = [k.index for k in self.keyframes]
        if len(indices) != len(set(indices)):
            raise ValueError("duplicate keyframe indices in timeline")
        for k in self.keyframes:
            if k.index >= self.frame_count:
                raise ValueError(f"keyframe index {k.index} >= frame_count {self.frame_count}")

    def add_span(self, span: TweenSpan) -> None:
        """Append a tween span; both endpoints must have keyframes."""
        have = {k.index for k in self.keyframes}
        if span.start_index not in have or span.end_index not in have:
            raise ValueError(
                f"span {span.start_index}->{span.end_index} references missing keyframes; "
                f"have {sorted(have)}"
            )
        self.spans.append(span)

    def to_dict(self) -> dict:
        return {
            "frame_count": self.frame_count,
            "keyframes": [k.to_dict() for k in sorted(self.keyframes, key=lambda k: k.index)],
            "spans": [s.to_dict() for s in self.spans],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Timeline":
        return cls(
            frame_count=d["frame_count"],
            keyframes=[Keyframe.from_dict(k) for k in d.get("keyframes", [])],
            spans=[TweenSpan.from_dict(s) for s in d.get("spans", [])],
        )

    def to_json(self) -> str:
        return _dumps(self.to_dict())

    @classmethod
    def from_json(cls, s: str) -> "Timeline":
        return cls.from_dict(json.loads(s))


# ----------------------------------------------------------------------
# Library / Scene / Document
# ----------------------------------------------------------------------
@dataclass
class LibrarySymbol:
    """A named symbol owning a nested Timeline (symbol-in-symbol nesting)."""

    name: str
    timeline: Timeline

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name:
            raise ValueError("LibrarySymbol.name must be a non-empty str")
        if not isinstance(self.timeline, Timeline):
            raise TypeError("LibrarySymbol.timeline must be a Timeline")

    def to_dict(self) -> dict:
        return {"name": self.name, "timeline": self.timeline.to_dict()}

    @classmethod
    def from_dict(cls, d: dict) -> "LibrarySymbol":
        return cls(name=d["name"], timeline=Timeline.from_dict(d["timeline"]))

    def to_json(self) -> str:
        return _dumps(self.to_dict())

    @classmethod
    def from_json(cls, s: str) -> "LibrarySymbol":
        return cls.from_dict(json.loads(s))


@dataclass
class Scene:
    """Root scene: ordered layers + symbol library."""

    layers: List[Layer] = field(default_factory=list)
    library: Dict[str, LibrarySymbol] = field(default_factory=dict)

    def __post_init__(self):
        self.layers = [l if isinstance(l, Layer) else Layer(**l) for l in self.layers]
        for name, sym in self.library.items():
            if not isinstance(sym, LibrarySymbol):
                raise TypeError(f"Scene.library[{name!r}] must be a LibrarySymbol")
            if sym.name != name:
                raise ValueError(f"library key {name!r} != symbol name {sym.name!r}")

    def to_dict(self) -> dict:
        return {
            "layers": [l.to_dict() for l in self.layers],
            "library": {name: self.library[name].to_dict() for name in sorted(self.library)},
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Scene":
        return cls(
            layers=[Layer.from_dict(l) for l in d.get("layers", [])],
            library={k: LibrarySymbol.from_dict(v) for k, v in d.get("library", {}).items()},
        )


@dataclass
class Document:
    """Root document: stage + frame rate + background + root Scene."""

    stage_width: int = 550
    stage_height: int = 400
    frame_rate: int = 12
    background_color: Color = field(default_factory=lambda: Color(r=255, g=255, b=255, a=255))
    scene: Scene = field(default_factory=Scene)

    def __post_init__(self):
        for name in ("stage_width", "stage_height", "frame_rate"):
            v = getattr(self, name)
            if not isinstance(v, int) or isinstance(v, bool) or v <= 0:
                raise ValueError(f"Document.{name} must be a positive int")
        if not isinstance(self.background_color, Color):
            raise TypeError("Document.background_color must be a Color")
        if not isinstance(self.scene, Scene):
            raise TypeError("Document.scene must be a Scene")

    def to_dict(self) -> dict:
        return {
            "stage_width": self.stage_width,
            "stage_height": self.stage_height,
            "frame_rate": self.frame_rate,
            "background_color": self.background_color.to_dict(),
            "scene": self.scene.to_dict(),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Document":
        return cls(
            stage_width=d["stage_width"],
            stage_height=d["stage_height"],
            frame_rate=d["frame_rate"],
            background_color=Color.from_dict(d["background_color"]),
            scene=Scene.from_dict(d["scene"]),
        )

    def to_json(self) -> str:
        return _dumps(self.to_dict())

    @classmethod
    def from_json(cls, s: str) -> "Document":
        return cls.from_dict(json.loads(s))
