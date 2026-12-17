"""flashx_shell.selection — stage selection model + geometry (rung005).

PURE PYTHON: no gi import anywhere in this module, so the selection
MODEL stays headless-testable independent of any UI toolkit. Per the
UI_SPEC stage grammar (layer 1): click selects the topmost instance
under the point, shift-click toggles membership preserving
first-selected order, marquee selects every instance whose bbox
intersects the rect, and a selection exposes 8 handles (4 corners + 4
edge midpoints) of its combined bbox.

Geometry law: an instance's bbox is the AXIS-ALIGNED bbox of the
transformed outline points of its symbol's frame-0 shapes (control and
end points of every QuadraticEdge, mapped through the placed
TransformMatrix — the shared [a c tx; b d ty] convention from
flashx_ir.export_svg._apply).

Instance identity: a placed instance is addressed by the id tuple
(layer_index, depth) — Scene.layers is an ordered list and Layer depth
slots are unique per layer, so the pair is stable and unique within a
document.

Float formatting: the shared convention (flashx_ir.export_bundle._fmt /
export_svg._fmt) — fixed 2 decimals, trailing zeros stripped,
locale-free.
"""

from __future__ import annotations

import json
from typing import List, Optional, Tuple

from flashx_ir.model import Document, PlacedInstance, TransformMatrix

__all__ = [
    "InstanceId",
    "Selection",
    "handles",
    "placed_bbox",
    "selection_payload",
]

# (layer_index, depth)
InstanceId = Tuple[int, int]

BBox = Tuple[float, float, float, float]  # (x0, y0, x1, y1)


def _fmt(v: float) -> str:
    """Fixed 2-decimal formatting, trailing zeros stripped, locale-free
    (same convention as flashx_ir.export_svg._fmt)."""
    s = f"{float(v):.2f}".rstrip("0").rstrip(".")
    if s in ("", "-", "-0"):
        return "0"
    return s


def _apply(m: TransformMatrix, x: float, y: float) -> Tuple[float, float]:
    """Apply [a c tx; b d ty] to (x, y) (export_svg convention)."""
    return (m.a * x + m.c * y + m.tx, m.b * x + m.d * y + m.ty)


def placed_bbox(doc: Document, instance: PlacedInstance) -> BBox:
    """Axis-aligned bbox of the instance's transformed frame-0 geometry.

    Resolves the placed symbol in the document library, collects every
    control/end point of the frame-0 shapes' outlines, maps them through
    the placed transform, and takes min/max per axis. Raises KeyError
    for an unknown symbol and ValueError when the symbol has no geometry.
    """
    symbol = doc.scene.library[instance.symbol_name]
    points: List[Tuple[float, float]] = []
    for keyframe in symbol.timeline.keyframes:
        if keyframe.index != 0:
            continue
        for shape in keyframe.shapes:
            for edge in shape.outline:
                points.append(_apply(instance.transform, *edge.control))
                points.append(_apply(instance.transform, *edge.end))
    if not points:
        raise ValueError(
            f"symbol {instance.symbol_name!r} has no frame-0 geometry"
        )
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return (min(xs), min(ys), max(xs), max(ys))


def handles(bbox: BBox) -> List[Tuple[float, float, str]]:
    """8 selection handles of a bbox: 4 corners + 4 edge midpoints,
    roles nw / n / ne / e / se / s / sw / w in that fixed order."""
    x0, y0, x1, y1 = bbox
    mx = (x0 + x1) / 2.0
    my = (y0 + y1) / 2.0
    return [
        (x0, y0, "nw"),
        (mx, y0, "n"),
        (x1, y0, "ne"),
        (x1, my, "e"),
        (x1, y1, "se"),
        (mx, y1, "s"),
        (x0, y1, "sw"),
        (x0, my, "w"),
    ]


class Selection:
    """Ordered set of placed-instance ids on a document's stage.

    UI-independent: every method takes plain coordinates/rects and
    derives everything else from the IR (no gi, no widgets, no state
    beyond the ordered id list). Membership order is first-selected
    first; stage order for traversal is layer index ascending, then
    depth ascending.
    """

    def __init__(self, doc: Document) -> None:
        self._doc = doc
        self._ids: List[InstanceId] = []

    # -- traversal -----------------------------------------------------

    def _stage_order(self) -> List[Tuple[InstanceId, BBox]]:
        out: List[Tuple[InstanceId, BBox]] = []
        for li, layer in enumerate(self._doc.scene.layers):
            for depth in layer.ordered_depths():
                inst = layer.slots[depth]
                out.append(((li, depth), placed_bbox(self._doc, inst)))
        return out

    # -- geometry ------------------------------------------------------

    def instance_bbox(self, instance_id: InstanceId) -> BBox:
        li, depth = instance_id
        layer = self._doc.scene.layers[li]
        return placed_bbox(self._doc, layer.slots[depth])

    def combined_bbox(self) -> Optional[BBox]:
        """Union bbox of all selected members; None when nothing is selected."""
        boxes = [self.instance_bbox(iid) for iid in self._ids]
        if not boxes:
            return None
        return (
            min(b[0] for b in boxes),
            min(b[1] for b in boxes),
            max(b[2] for b in boxes),
            max(b[3] for b in boxes),
        )

    # -- grammar ---------------------------------------------------------

    def hit_test(self, x: float, y: float) -> Optional[InstanceId]:
        """Topmost instance whose bbox contains (x, y), else None.

        Topmost = highest depth slot within a layer; later layers sit
        above earlier ones (reverse stage order, first match wins).
        """
        for iid, (x0, y0, x1, y1) in reversed(self._stage_order()):
            if x0 <= x <= x1 and y0 <= y <= y1:
                return iid
        return None

    def click(self, x: float, y: float) -> Optional[InstanceId]:
        """Plain click: selection becomes the topmost hit (or empties)."""
        iid = self.hit_test(x, y)
        self._ids = [iid] if iid is not None else []
        return iid

    def shift_click(self, x: float, y: float) -> List[InstanceId]:
        """Shift-click: toggle hit membership, preserving first-selected order."""
        iid = self.hit_test(x, y)
        if iid is not None:
            if iid in self._ids:
                self._ids.remove(iid)
            else:
                self._ids.append(iid)
        return list(self._ids)

    def marquee(self, rect: Tuple[float, float, float, float]) -> List[InstanceId]:
        """Marquee: selection becomes every instance whose bbox intersects
        the rect (normalized), in stage order."""
        rx0, ry0, rx1, ry1 = rect
        rx0, rx1 = min(rx0, rx1), max(rx0, rx1)
        ry0, ry1 = min(ry0, ry1), max(ry0, ry1)
        self._ids = []
        for iid, (x0, y0, x1, y1) in self._stage_order():
            if x0 <= rx1 and x1 >= rx0 and y0 <= ry1 and y1 >= ry0:
                self._ids.append(iid)
        return list(self._ids)

    # -- state -----------------------------------------------------------

    @property
    def selected_ids(self) -> List[InstanceId]:
        return list(self._ids)


def selection_payload(doc: Document, selection: Optional[Selection] = None) -> str:
    """Deterministic JSON for the surface's selection-data layer.

    Keys sorted, compact separators, coordinates emitted as fixed-format
    strings (the shared _fmt convention — the page script parses them
    with Number(), rung006 wiring). With no selection the payload carries
    every instance bbox and an empty selection/handles set.
    """
    instances = [
        {"bbox": [_fmt(v) for v in bbox], "depth": depth, "layer": li}
        for (li, depth), bbox in Selection(doc)._stage_order()
    ]
    sel_ids: Optional[list] = None
    handle_list: List[list] = []
    if selection is not None:
        sel_ids = [[li, depth] for (li, depth) in selection.selected_ids]
        combined = selection.combined_bbox()
        if combined is not None:
            handle_list = [
                [_fmt(x), _fmt(y), role] for x, y, role in handles(combined)
            ]
    return json.dumps(
        {"handles": handle_list, "instances": instances, "selection": sel_ids},
        sort_keys=True,
        separators=(",", ":"),
    )
