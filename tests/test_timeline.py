"""rung007 — timeline grammar tests (layers, F5/F6/F7, playhead scrub).

RED-LEG IDIOM: branched on the existence of flashx_shell.timeline so the
unpatched tree yields a clean assertion failure (pytest rc=1), not a
collection error (rc=2).
"""

import importlib.util
import os
import sys

import pytest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_REPO_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from flashx_ir import (  # noqa: E402
    Color,
    Document,
    Keyframe,
    Layer,
    PlacedInstance,
    Shape,
    Timeline,
    TransformMatrix,
)

HAS_TL = importlib.util.find_spec("flashx_shell.timeline") is not None

if not HAS_TL:

    def test_timeline_red_leg():
        assert False, "flashx_shell.timeline not implemented yet (RED leg)"

else:
    from flashx_ir import QuadraticEdge, Scene  # noqa: E402
    from flashx_shell.timeline import (  # noqa: E402
        add_layer,
        delete_layer,
        insert_blank_keyframe,
        insert_frame,
        insert_keyframe,
        playhead_scrub,
        rename_layer,
        set_locked,
        set_visible,
    )

    def _doc_one_layer(name="Layer 1"):
        doc = Document()
        doc.scene.layers.append(Layer(name=name))
        return doc

    def _placement(symbol="sym", depth=1, tx=0.0):
        return PlacedInstance(
            symbol, TransformMatrix(1, 0, 0, 1, tx, 0.0), depth=depth
        )

    def _square():
        return Shape(
            fill=Color(255, 0, 0),
            outline=[
                QuadraticEdge(control=(0.0, 0.0), end=(10.0, 0.0)),
                QuadraticEdge(control=(10.0, 0.0), end=(0.0, 0.0)),
            ],
        )

    # ------------------------------------------------------------------
    # (a) layer ops: default naming, ordering, delete refusal, flags
    # ------------------------------------------------------------------
    def test_add_layer_default_names_flash_numbered_and_unique():
        doc = _doc_one_layer("Layer 1")
        l2 = add_layer(doc)
        assert l2.name == "Layer 2"
        l3 = add_layer(doc)
        assert l3.name == "Layer 3"
        # a user-named layer that collides with the next default is skipped
        add_layer(doc, name="Layer 4")
        l5 = add_layer(doc)
        assert l5.name == "Layer 5"
        # new layer lands ABOVE the current top of stack (appended last)
        assert doc.scene.layers[-1] is l5

    def test_add_layer_explicit_name_used_verbatim():
        doc = _doc_one_layer("Layer 1")
        bg = add_layer(doc, name="bg")
        assert bg.name == "bg"

    def test_delete_layer_refuses_last_layer_and_removes_named():
        doc = _doc_one_layer("Layer 1")
        with pytest.raises(ValueError):
            delete_layer(doc, doc.scene.layers[0])
        extra = add_layer(doc, name="extra")
        delete_layer(doc, extra)
        assert [l.name for l in doc.scene.layers] == ["Layer 1"]

    def test_rename_and_flags_carry_the_gate_state():
        layer = _doc_one_layer().scene.layers[0]
        rename_layer(layer, "sky")
        assert layer.name == "sky"
        assert layer.visible is True and layer.locked is False
        set_visible(layer, False)
        set_locked(layer, True)
        assert layer.visible is False and layer.locked is True
        set_visible(layer, True)
        set_locked(layer, False)
        assert layer.visible is True and layer.locked is False
        with pytest.raises(ValueError):
            rename_layer(layer, "")
        with pytest.raises(TypeError):
            set_visible(layer, "yes")

    # ------------------------------------------------------------------
    # (b) F5: frame insert extends duration, no keyframe, idempotent
    # ------------------------------------------------------------------
    def test_f5_extends_duration_without_keyframes():
        tl = Timeline(frame_count=1)
        insert_frame(tl, 5)
        assert tl.frame_count == 5
        assert tl.keyframes == []
        # re-F5 at the same index extends, not duplicates
        insert_frame(tl, 5)
        assert tl.frame_count == 5
        # F5 inside the existing duration never shortens it
        insert_frame(tl, 3)
        assert tl.frame_count == 5
        with pytest.raises(ValueError):
            insert_frame(tl, 0)
        with pytest.raises(ValueError):
            insert_frame(tl, "5")

    # ------------------------------------------------------------------
    # (c) F6: keyframe copies previous keyframe content, idempotent
    # ------------------------------------------------------------------
    def test_f6_copies_previous_keyframe_content_deeply():
        doc = _doc_one_layer()
        layer = doc.scene.layers[0]
        tl = layer.timeline
        tl.frame_count = 10
        inst = _placement(tx=42.0)
        tl.keyframes.append(Keyframe(index=0, placements=[inst], shapes=[]))
        insert_keyframe(tl, 5)
        kf = [k for k in tl.keyframes if k.index == 4][0]
        assert len(kf.placements) == 1
        cp = kf.placements[0]
        assert cp is not inst
        assert cp.to_dict() == inst.to_dict()
        # deep copy: mutating the copy leaves the source untouched
        cp.transform.tx = 0.0
        assert inst.transform.tx == 42.0
        # re-F6 at the same frame is a no-op, never a duplicate keyframe
        insert_keyframe(tl, 5)
        assert len([k for k in tl.keyframes if k.index == 4]) == 1
        assert len(tl.keyframes) == 2
        # F6 outside the duration is rejected
        with pytest.raises(ValueError):
            insert_keyframe(tl, 11)
        with pytest.raises(ValueError):
            insert_keyframe(tl, 0)

    def test_f6_on_empty_timeline_makes_empty_keyframe():
        tl = Timeline(frame_count=3)
        insert_keyframe(tl, 1)
        assert [k.index for k in tl.keyframes] == [0]
        assert tl.keyframes[0].placements == []
        assert tl.keyframes[0].shapes == []

    # ------------------------------------------------------------------
    # (d) F7: blank keyframe, IR blank flag round-trips
    # ------------------------------------------------------------------
    def test_f7_blank_keyframe_is_empty_and_flagged():
        doc = _doc_one_layer()
        tl = doc.scene.layers[0].timeline
        tl.frame_count = 10
        tl.keyframes.append(Keyframe(index=0, placements=[_placement()]))
        insert_blank_keyframe(tl, 6)
        kf = [k for k in tl.keyframes if k.index == 5][0]
        assert kf.blank is True
        assert kf.placements == [] and kf.shapes == []
        # re-F7 at the same frame is a no-op
        insert_blank_keyframe(tl, 6)
        assert len([k for k in tl.keyframes if k.index == 5]) == 1
        # F6 on an existing plain keyframe does not blank it
        insert_keyframe(tl, 1)
        assert tl.keyframes[0].blank is False

    def test_keyframe_blank_flag_round_trips_through_json():
        kf = Keyframe(index=3, blank=True)
        rt = Keyframe.from_json(kf.to_json())
        assert rt.blank is True
        assert Keyframe(index=3).to_dict()["blank"] is False

    def test_layer_carries_timeline_and_gate_flags_through_json():
        doc = _doc_one_layer("Layer 1")
        layer = doc.scene.layers[0]
        set_visible(layer, False)
        set_locked(layer, True)
        insert_frame(layer.timeline, 4)
        rt = Document.from_json(doc.to_json())
        rl = rt.scene.layers[0]
        assert rl.visible is False and rl.locked is True
        assert rl.timeline.frame_count == 4

    # ------------------------------------------------------------------
    # (e) playhead scrub: per-layer snapshot from nearest keyframe <= frame
    # ------------------------------------------------------------------
    def test_scrub_snapshot_follows_nearest_keyframe_and_blank_gap():
        doc = _doc_one_layer()
        tl = doc.scene.layers[0].timeline
        tl.frame_count = 12
        inst = _placement(tx=7.0)
        tl.keyframes.append(Keyframe(index=0, placements=[inst]))
        # F6 at frame 5 -> index 4 carries the instance forward
        insert_keyframe(tl, 5)
        # F7 at frame 8 -> index 7 blanks it
        insert_blank_keyframe(tl, 8)
        snap = playhead_scrub(doc, 1)
        assert snap["Layer 1"] == [inst]
        assert playhead_scrub(doc, 4)["Layer 1"] == [inst]
        assert playhead_scrub(doc, 5)["Layer 1"] == [inst]
        assert playhead_scrub(doc, 7)["Layer 1"] == [inst]
        assert playhead_scrub(doc, 8)["Layer 1"] == []
        assert playhead_scrub(doc, 12)["Layer 1"] == []
        with pytest.raises(ValueError):
            playhead_scrub(doc, 0)

    def test_scrub_per_layer_invisible_layer_renders_empty():
        doc = _doc_one_layer("Layer 1")
        tl = doc.scene.layers[0].timeline
        tl.frame_count = 6
        tl.keyframes.append(Keyframe(index=0, placements=[_placement()]))
        top = add_layer(doc, name="top")
        set_visible(top, False)
        top.timeline.frame_count = 6
        top.timeline.keyframes.append(Keyframe(index=0, placements=[_placement()]))
        snap = playhead_scrub(doc, 1)
        # visibility is the render gate: hidden layer contributes nothing,
        # locked layers still render (lock is an edit gate)
        assert snap["Layer 1"] != []
        assert snap["top"] == []
        set_visible(top, True)
        set_locked(top, True)
        snap = playhead_scrub(doc, 1)
        assert snap["top"] != []

    # ------------------------------------------------------------------
    # (f) surface: timeline region rows, frame cells, playhead, determinism
    # ------------------------------------------------------------------
    from flashx_shell.surface import surface_html  # noqa: E402

    def _count_marker(out, marker):
        return out.count(marker)

    def test_surface_timeline_region_renders_rows_cells_playhead():
        doc = _doc_one_layer()
        layer = doc.scene.layers[0]
        set_locked(layer, True)
        tl = layer.timeline
        tl.frame_count = 10
        tl.keyframes.append(Keyframe(index=0, placements=[_placement()]))
        insert_blank_keyframe(tl, 6)
        out = surface_html(doc)
        assert '<div id="timeline">' in out
        assert '<div id="playhead" data-frame="1"></div>' in out
        # rung015: rows carry data-layer-index (the bottom-to-top scene index
        # the client sends in the tl_* layer args) alongside data-layer
        assert '<div class="layer-row" data-layer="Layer 1" data-layer-index="0">' in out
        assert '<span class="layer-name">Layer 1</span>' in out
        assert '<span class="layer-eye" data-visible="on">eye</span>' in out
        assert '<span class="layer-lock" data-locked="on">lock</span>' in out
        # exactly 20 frame cells for this single-row doc (N=20 window)
        assert _count_marker(out, '<span class="cell') == 20
        # frame 1 is a keyframe cell; frame 6 is a blank keyframe cell;
        # frame 7 is an ordinary in-duration cell
        assert '<span class="cell kf" data-frame="1"></span>' in out
        assert '<span class="cell kf blank" data-frame="6"></span>' in out
        assert '<span class="cell" data-frame="7"></span>' in out
        # frames beyond the layer's duration render as out cells
        assert '<span class="cell out" data-frame="11"></span>' in out

    def test_surface_timeline_rows_top_layer_first():
        doc = _doc_one_layer("Layer 1")
        add_layer(doc, name="top")
        out = surface_html(doc)
        i_top = out.index('data-layer="top"')
        i_bottom = out.index('data-layer="Layer 1"')
        assert i_top < i_bottom

    def test_surface_timeline_bytes_deterministic_and_distinct():
        d1 = _doc_one_layer()
        d2 = _doc_one_layer()
        o1 = surface_html(d1)
        assert surface_html(d2) == o1
        assert surface_html(d1) == o1
        d3 = _doc_one_layer()
        set_visible(d3.scene.layers[0], False)
        o3 = surface_html(d3)
        assert o3 != o1
        assert o1.endswith("\n") and o3.endswith("\n")
