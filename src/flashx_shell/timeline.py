"""flashx_shell.timeline — timeline grammar model (rung007, model-only).

PURE PYTHON: no gi import anywhere in this module. Implements the Flash
MX timeline grammar from docs/UI_SPEC.md section 3 item 3 (layer 1):

  "Timeline grammar: click frame / layer; keyframe insert (F6), frame
   insert (F5), blank keyframe (F7)"

operating on the flashx_ir Document through its public API only.

Conventions (documented, tested):

- Scene.layers is ordered BOTTOM-TO-TOP; add_layer appends, so a new
  layer sits ABOVE the current top of the stack (Flash MX behavior).
- Frame numbers in this module's public ops are 1-BASED (the Flash UI
  counts frames from 1, the frame ruler and playhead included); the IR
  Keyframe.index stays 0-based, so keyframe index == frame - 1.
- Default layer names follow Flash numbering: "Layer 1", "Layer 2", ...
  The counter always picks the smallest suffix not already taken.
- The last remaining layer cannot be deleted (Flash refuses).
- visible (eye) is the render gate: hidden layers contribute nothing to
  a scrub snapshot. locked (lock) is an edit gate only: locked layers
  still render. The model carries the flags; the wiring is a later rung.

Keyboard semantics (F5/F6/F7) are named in the op contracts below; the
actual key wiring is a later rung.
"""

from __future__ import annotations

from flashx_ir import Document, Keyframe, Layer, Shape, Timeline

__all__ = [
    "FRAME_WINDOW",
    "add_layer",
    "delete_layer",
    "insert_frame",
    "insert_keyframe",
    "insert_blank_keyframe",
    "playhead_scrub",
    "rename_layer",
    "set_locked",
    "set_visible",
]

# Frames the surface renders per layer row (docs/UI_SPEC.md section 0:
# frame ruler numbered every 5 frames; the 20-frame window is the
# documented render window for the timeline region, rung007).
FRAME_WINDOW = 20


# ----------------------------------------------------------------------
# Layer ops
# ----------------------------------------------------------------------
def add_layer(doc: Document, name: str | None = None) -> Layer:
    """Append a layer ABOVE the current top of the stack (Flash MX).

    Default names use Flash numbering ("Layer 2" style) and are unique
    across the document: the smallest unused suffix wins.
    """
    scene = doc.scene
    if name is None:
        taken = {layer.name for layer in scene.layers}
        n = 1
        while f"Layer {n}" in taken:
            n += 1
        name = f"Layer {n}"
    layer = Layer(name=name)
    scene.layers.append(layer)
    return layer


def delete_layer(doc: Document, layer: Layer) -> None:
    """Delete a layer; refuses to delete the last remaining layer."""
    scene = doc.scene
    if len(scene.layers) <= 1:
        raise ValueError("cannot delete the last layer")
    for i, candidate in enumerate(scene.layers):
        if candidate is layer:
            del scene.layers[i]
            return
    raise ValueError(f"layer {layer.name!r} is not in this document")


def rename_layer(layer: Layer, name: str) -> None:
    if not isinstance(name, str) or not name:
        raise ValueError("Layer.name must be a non-empty str")
    layer.name = name


def set_visible(layer: Layer, visible: bool) -> None:
    """Eye column: the render gate."""
    if not isinstance(visible, bool):
        raise TypeError("Layer.visible must be bool")
    layer.visible = visible


def set_locked(layer: Layer, locked: bool) -> None:
    """Lock column: the edit gate (rendering is unaffected)."""
    if not isinstance(locked, bool):
        raise TypeError("Layer.locked must be bool")
    layer.locked = locked


# ----------------------------------------------------------------------
# Frame ops (F5/F6/F7) on a layer's Timeline
# ----------------------------------------------------------------------
def _check_frame(frame: int) -> int:
    if not isinstance(frame, int) or isinstance(frame, bool):
        raise ValueError(f"frame must be a positive 1-based int, got {frame!r}")
    if frame < 1:
        raise ValueError(f"frame must be >= 1 (1-based), got {frame}")
    return frame


def insert_frame(timeline: Timeline, frame: int) -> None:
    """F5 — frame insert: extends the timeline duration to cover
    `frame` without creating any keyframe. Idempotent: re-F5 at the
    same frame extends (to the same duration), never duplicates.
    """
    _check_frame(frame)
    if frame > timeline.frame_count:
        timeline.frame_count = frame


def _previous_content(timeline: Timeline, index0: int):
    """Deep copies of the nearest keyframe's content strictly before
    `index0` (F6's copy-previous semantics). No predecessor -> empty."""
    prev = [k for k in timeline.keyframes if k.index < index0]
    if not prev:
        return [], []
    src = max(prev, key=lambda k: k.index)
    placements = [type(p).from_dict(p.to_dict()) for p in src.placements]
    shapes = [type(s).from_dict(s.to_dict()) for s in src.shapes]
    return placements, shapes


def _upsert_keyframe(timeline: Timeline, frame: int, blank: bool) -> None:
    _check_frame(frame)
    index0 = frame - 1
    if index0 >= timeline.frame_count:
        raise ValueError(
            f"frame {frame} is beyond the timeline duration "
            f"({timeline.frame_count} frames); extend with F5 first"
        )
    if any(k.index == index0 for k in timeline.keyframes):
        return  # idempotent: a keyframe already holds this frame
    if blank:
        placements, shapes = [], []
    else:
        placements, shapes = _previous_content(timeline, index0)
    timeline.keyframes.append(
        Keyframe(index=index0, placements=placements, shapes=shapes, blank=blank)
    )
    timeline.keyframes.sort(key=lambda k: k.index)


def insert_keyframe(timeline: Timeline, frame: int) -> None:
    """F6 — keyframe insert at `frame`: copies the previous keyframe's
    content (deep copy). Idempotent: re-F6 at the same frame is a no-op,
    never a duplicate keyframe.
    """
    _upsert_keyframe(timeline, frame, blank=False)


def insert_blank_keyframe(timeline: Timeline, frame: int) -> None:
    """F7 — blank keyframe insert at `frame`: an empty, blank-flagged
    keyframe that ends the carried content. Idempotent like F6.
    """
    _upsert_keyframe(timeline, frame, blank=True)


# ----------------------------------------------------------------------
# Playhead scrub
# ----------------------------------------------------------------------
def playhead_scrub(doc: Document, frame: int) -> dict:
    """Per-layer active content snapshot at 1-based `frame`.

    For each layer the nearest keyframe at or before the playhead holds;
    a blank keyframe (or no keyframe at all) yields an empty snapshot.
    Invisible (eye-off) layers contribute nothing — visibility is the
    render gate. Locked layers still render (lock is an edit gate).
    Returns {layer_name: [instances]} with placements first, then
    shapes, in keyframe order (deterministic).
    """
    _check_frame(frame)
    index0 = frame - 1
    snapshot: dict = {}
    for layer in doc.scene.layers:
        if not layer.visible:
            snapshot[layer.name] = []
            continue
        held = [k for k in layer.timeline.keyframes if k.index <= index0]
        if not held:
            snapshot[layer.name] = []
            continue
        kf = max(held, key=lambda k: k.index)
        snapshot[layer.name] = list(kf.placements) + list(kf.shapes)
    return snapshot
