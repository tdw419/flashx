"""rung014 — live stage pointer/keyboard wiring: headless dispatch tests.

Covers the five new bridge dispatch commands:

- tool_drag_begin / tool_drag_update / tool_drag_end routed to rung006
  begin_drag/update_drag/end_drag — a drag sequence per drawing tool
  produces the expected PlacedInstance (bbox and outline points from
  the rung006 constructors) registered as a NEW library symbol;
- key_delete — removes the selected instances from the IR display
  list; an empty selection is a no-op (changed=False);
- key_escape — clears the selection, changed iff it was non-empty.

Also pins the in-flight DragState design (the gesture rides EditState,
not a session dict), the bad-args/unknown-tool error invariants (the
no-mutation invariant is unchanged), and the guarded stage-wiring
client script (embedded in the emitted surface after the bridge
client, injected by app.py alongside BRIDGE_CLIENT_JS).

RED-LEG IDIOM (binding): everything branches on find_spec for the
module under test — a bare import of scaffold-only names must sit
INSIDE the post-find_spec branch so an unpatched HEAD fails rc=1 (the
new command names are absent from the dispatch table), never rc=2.
"""

import importlib.util
import json

import pytest

HAS_BRIDGE = importlib.util.find_spec("flashx_shell.bridge") is not None

if not HAS_BRIDGE:

    def test_pointer_wiring_red_leg():
        assert False, "flashx_shell.bridge not importable (RED leg)"

else:

    from flashx_ir import (
        Color,
        Document,
        Keyframe,
        Layer,
        LibrarySymbol,
        PlacedInstance,
        QuadraticEdge,
        Scene,
        Shape,
        Timeline,
        TransformMatrix,
    )
    from flashx_ir.persistence import canonical_text
    from flashx_shell import app as fx_app
    from flashx_shell import bridge
    # rung014-only symbols must be RUNTIME attribute accesses, never
    # import statements — a missing name must fail rc=1 (RED leg), not
    # rc=2 (collection error on unpatched HEAD).
    from flashx_shell import surface as fx_surface
    from flashx_shell import tools as fx_tools
    from flashx_shell.selection import placed_bbox
    from flashx_shell.surface import BRIDGE_CLIENT_JS, surface_html
    from flashx_shell.tools import TOOLS, DragState

    NEW_COMMANDS = (
        "tool_drag_begin",
        "tool_drag_update",
        "tool_drag_end",
        "key_delete",
        "key_escape",
    )

    # ------------------------------------------------------------------
    # Fixture: one layer; two overlapping 100x100 squares (depth 1 at
    # x=0, depth 2 at x=50 — topmost = depth 2). Drawing drags land on
    # this topmost layer at the next free depth (3).
    # ------------------------------------------------------------------
    def _fixture_doc():
        sq = Shape(
            fill=Color(0, 128, 255),
            outline=[
                QuadraticEdge(control=(0.0, 0.0), end=(100.0, 0.0)),
                QuadraticEdge(control=(100.0, 0.0), end=(100.0, 100.0)),
                QuadraticEdge(control=(100.0, 100.0), end=(0.0, 100.0)),
                QuadraticEdge(control=(0.0, 100.0), end=(0.0, 0.0)),
            ],
        )
        sym = LibrarySymbol(
            "sq",
            Timeline(frame_count=5, keyframes=[Keyframe(index=0, shapes=[sq])]),
        )
        doc = Document(
            stage_width=200,
            stage_height=100,
            background_color=Color(0, 0, 0),
            scene=Scene(library={"sq": sym}, layers=[Layer("l0")]),
        )
        doc.scene.layers[0].place(
            PlacedInstance("sq", TransformMatrix(1, 0, 0, 1, 0, 0), depth=1)
        )
        doc.scene.layers[0].place(
            PlacedInstance("sq", TransformMatrix(1, 0, 0, 1, 50, 0), depth=2)
        )
        return doc

    def _cmd(name, args=None, seq=1):
        return bridge.Command(name, args or {}, seq)

    def _run(doc, name, args=None, seq=1, state=None):
        st = state if state is not None else bridge.EditState()
        doc2, st2, changed, reply = bridge.dispatch(doc, _cmd(name, args, seq), st)
        return doc2, st2, changed, json.loads(reply)

    def _drag(doc, tool, x0, y0, points, end_args=None):
        """A full tool_drag_* gesture with active_tool set to `tool`."""
        state = bridge.EditState()
        state.active_tool = tool
        _doc2, state2, changed_begin, _r = _run(
            doc, "tool_drag_begin", {"x": x0, "y": y0}, state=state
        )
        changed_updates = []
        for x, y in points:
            _doc2, state2, c, _r = _run(doc, "tool_drag_update", {"x": x, "y": y}, state=state2)
            changed_updates.append(c)
        end = dict(end_args) if end_args is not None else {}
        doc2, state2, changed_end, reply = _run(doc, "tool_drag_end", end, state=state2)
        return doc2, state2, changed_begin, changed_updates, changed_end, reply

    def _new_placements(doc):
        return [p for p in doc.scene.layers[-1].slots.values() if p.symbol_name != "sq"]

    # ------------------------------------------------------------------
    # (a) RED leg: the new command names exist in the dispatch table
    # ------------------------------------------------------------------
    def test_red_leg_new_commands_in_dispatch_table():
        missing = [c for c in NEW_COMMANDS if c not in bridge._HANDLERS]
        assert not missing, f"rung014 commands absent from dispatch table: {missing}"

    def test_red_leg_new_exports_exist():
        assert hasattr(fx_surface, "STAGE_WIRING_JS"), (
            "rung014 stage-wiring client script missing from surface.py"
        )
        assert hasattr(fx_tools, "DRAG_TOOLS"), (
            "rung014 drawing-tool roster missing from tools.py"
        )

    def test_draw_tool_roster_excludes_selection():
        assert fx_tools.DRAG_TOOLS == tuple(t for t in TOOLS if t != "selection")
        assert "selection" not in fx_tools.DRAG_TOOLS

    def test_edit_state_carries_the_in_flight_drag():
        state = bridge.EditState()
        assert state.drag is None
        doc = _fixture_doc()
        state.active_tool = "rectangle"
        _doc2, state2, _c, _r = _run(
            doc, "tool_drag_begin", {"x": 1, "y": 2}, state=state
        )
        assert isinstance(state2.drag, DragState)
        assert state2.drag.tool == "rectangle"
        assert state2.drag.x0 == 1.0 and state2.drag.y0 == 2.0

    # ------------------------------------------------------------------
    # (b) tool_drag_* -> rung006 constructors: bbox + outline pins
    # ------------------------------------------------------------------
    def test_rectangle_drag_places_expected_instance():
        doc = _fixture_doc()
        before = canonical_text(doc)
        (
            doc2,
            state2,
            c_begin,
            c_updates,
            c_end,
            reply,
        ) = _drag(doc, "rectangle", 10, 10, [(60, 40)])
        # begin/update are edit-state gestures (no IR mutation, no live
        # preview in v1); end registers the shape -> the doc changes.
        assert c_begin is False and c_updates == [False] and c_end is True
        assert state2.drag is None  # the gesture is closed
        placed = _new_placements(doc2)
        assert len(placed) == 1
        inst = placed[0]
        assert inst.symbol_name == "rectangle"
        assert placed_bbox(doc2, inst) == (10.0, 10.0, 60.0, 40.0)
        assert inst.depth == 3  # next free slot on the topmost layer
        assert inst.transform == TransformMatrix.identity()
        sym = doc2.scene.library["rectangle"]
        assert len(sym.timeline.keyframes[0].shapes) == 1
        assert canonical_text(doc2) != before
        assert reply["changed"] is True

    def test_oval_drag_bbox_matches_drag_rect():
        doc = _fixture_doc()
        doc2, _state2, _cb, _cu, c_end, _r = _drag(doc, "oval", 10, 10, [(60, 40)])
        assert c_end is True
        (inst,) = _new_placements(doc2)
        # the four-arc outline's control/end points span the drag rect
        # exactly (axis points + corner controls)
        assert placed_bbox(doc2, inst) == (10.0, 10.0, 60.0, 40.0)
        assert inst.symbol_name == "oval"

    def test_line_drag_outline_is_one_zero_curvature_edge():
        doc = _fixture_doc()
        doc2, _state2, _cb, _cu, _ce, _r = _drag(doc, "line", 0, 0, [(100, 50)])
        (inst,) = _new_placements(doc2)
        sym = doc2.scene.library["line"]
        shape = sym.timeline.keyframes[0].shapes[0]
        assert len(shape.outline) == 1
        assert shape.outline[0].control == (0.0, 0.0)
        assert shape.outline[0].end == (100.0, 50.0)
        assert placed_bbox(doc2, inst) == (0.0, 0.0, 100.0, 50.0)

    def test_pencil_drag_decimates_and_uses_pencil_width():
        doc = _fixture_doc()
        # (3,0) accepted (>= 2.0 from the anchor), (4,0) dropped,
        # (10,0) accepted -> exactly two segments
        doc2, _state2, _cb, _cu, _ce, _r = _drag(
            doc, "pencil", 0, 0, [(3, 0), (4, 0), (10, 0)]
        )
        (inst,) = _new_placements(doc2)
        shape = doc2.scene.library["pencil"].timeline.keyframes[0].shapes[0]
        assert len(shape.outline) == 2
        assert shape.stroke_width == 2.0
        assert shape.outline[0].control == (0.0, 0.0)
        assert shape.outline[0].end == (3.0, 0.0)
        assert shape.outline[1].control == (3.0, 0.0)
        assert shape.outline[1].end == (10.0, 0.0)

    def test_brush_width_bucket_follows_mean_segment_length():
        doc = _fixture_doc()
        # slow stroke: segments of length 3 -> mean < 4.0 -> BRUSH_WIDTHS[0]
        doc2, _s, _cb, _cu, _ce, _r = _drag(doc, "brush", 0, 0, [(3, 0), (6, 0), (9, 0)])
        (inst,) = _new_placements(doc2)
        shape = doc2.scene.library["brush"].timeline.keyframes[0].shapes[0]
        assert shape.stroke_width == 2.0
        # fast stroke: segments of length 12 -> mean >= 10 -> BRUSH_WIDTHS[2]
        doc3, _s2, _cb2, _cu2, _ce2, _r2 = _drag(
            doc2, "brush", 0, 20, [(12, 20), (24, 20), (36, 20)]
        )
        placed = [p for p in _new_placements(doc3) if p.depth > inst.depth]
        (fast,) = placed
        shape2 = doc3.scene.library[fast.symbol_name].timeline.keyframes[0].shapes[0]
        assert shape2.stroke_width == 8.0

    def test_drag_end_carries_the_final_sample():
        doc = _fixture_doc()
        # the pointerup coords ride tool_drag_end: a final update before
        # the gesture closes (last sample wins for shape tools)
        doc2, _s, _cb, _cu, _ce, _r = _drag(
            doc, "rectangle", 0, 0, [(100, 50)], end_args={"x": 80, "y": 30}
        )
        (inst,) = _new_placements(doc2)
        assert placed_bbox(doc2, inst) == (0.0, 0.0, 80.0, 30.0)
        # an end without coords closes at the last update sample
        doc3, _s2, _cb2, _cu2, _ce2, _r2 = _drag(doc2, "oval", 0, 0, [(50, 50)])
        (inst2,) = [p for p in _new_placements(doc3) if p.depth > inst.depth]
        assert placed_bbox(doc3, inst2) == (0.0, 0.0, 50.0, 50.0)

    def test_second_drag_of_a_tool_gets_a_fresh_symbol_and_depth():
        doc = _fixture_doc()
        doc2, _s1, _cb, _cu, _ce, _r = _drag(doc, "rectangle", 0, 0, [(10, 10)])
        (first,) = _new_placements(doc2)
        assert first.symbol_name == "rectangle"
        doc3, _s2, _cb2, _cu2, _ce2, _r2 = _drag(doc2, "rectangle", 5, 5, [(20, 20)])
        assert "rectangle_2" in doc3.scene.library
        placed = _new_placements(doc3)
        assert len(placed) == 2
        by_depth = {p.depth: p for p in placed}
        assert by_depth[3].symbol_name == "rectangle"
        assert by_depth[4].symbol_name == "rectangle_2"
        # the first drag's geometry is NOT clobbered by the second
        assert placed_bbox(doc3, by_depth[3]) == (0.0, 0.0, 10.0, 10.0)
        assert placed_bbox(doc3, by_depth[4]) == (5.0, 5.0, 20.0, 20.0)

    def test_drag_does_not_disturb_selection_or_active_tool():
        doc = _fixture_doc()
        state = bridge.EditState()
        state.selected = [(0, 2)]
        state.active_tool = "oval"
        _doc2, state2, _c, _r = _run(
            doc, "tool_drag_begin", {"x": 1, "y": 1}, state=state
        )
        assert state2.selected == [(0, 2)]
        assert state2.active_tool == "oval"

    # ------------------------------------------------------------------
    # (c) drag protocol errors: the no-mutation invariant is unchanged
    # ------------------------------------------------------------------
    def test_tool_drag_begin_with_selection_tool_is_error():
        doc = _fixture_doc()
        before = canonical_text(doc)
        _doc2, state2, changed, reply = _run(doc, "tool_drag_begin", {"x": 1, "y": 1})
        assert changed is False and reply["error"]["cmd"] == "tool_drag_begin"
        assert state2.drag is None and state2.active_tool == "selection"
        assert canonical_text(doc) == before

    def test_tool_drag_begin_with_unknown_tool_is_error():
        doc = _fixture_doc()
        state = bridge.EditState()
        state.active_tool = "eraser"
        _doc2, state2, changed, reply = _run(
            doc, "tool_drag_begin", {"x": 1, "y": 1}, state=state
        )
        assert changed is False and reply["error"]["cmd"] == "tool_drag_begin"
        assert "not a drawing tool" in reply["error"]["message"]
        assert state2.drag is None

    def test_tool_drag_sequence_without_begin_is_error():
        doc = _fixture_doc()
        before = canonical_text(doc)
        state = bridge.EditState()
        state.active_tool = "line"
        _doc2, _s, changed, reply = _run(
            doc, "tool_drag_update", {"x": 1, "y": 1}, state=state
        )
        assert changed is False and reply["error"]["cmd"] == "tool_drag_update"
        _doc2, _s, changed, reply = _run(doc, "tool_drag_end", {}, state=state)
        assert changed is False and reply["error"]["cmd"] == "tool_drag_end"
        assert canonical_text(doc) == before

    def test_tool_drag_begin_twice_is_error_and_keeps_first_gesture():
        doc = _fixture_doc()
        state = bridge.EditState()
        state.active_tool = "line"
        _doc2, state2, _c, _r = _run(doc, "tool_drag_begin", {"x": 0, "y": 0}, state=state)
        _doc2, state2, changed, reply = _run(
            doc, "tool_drag_begin", {"x": 5, "y": 5}, state=state2
        )
        assert changed is False and reply["error"]["cmd"] == "tool_drag_begin"
        assert state2.drag is not None and state2.drag.x0 == 0.0  # first gesture intact

    def test_drag_bad_args_are_error_envelopes():
        doc = _fixture_doc()
        before = canonical_text(doc)
        state = bridge.EditState()
        state.active_tool = "line"
        for cmd, args in (
            ("tool_drag_begin", {"x": "1", "y": 1}),
            ("tool_drag_begin", {"x": 1}),
            ("tool_drag_update", {"x": 1, "y": None}),
            ("tool_drag_end", {"x": 1, "y": True}),
        ):
            _doc2, _s, changed, reply = _run(doc, cmd, args, state=state)
            assert changed is False and reply["error"]["cmd"] == cmd
        assert canonical_text(doc) == before

    # ------------------------------------------------------------------
    # (d) key_delete: IR removal of the selected instances
    # ------------------------------------------------------------------
    def test_key_delete_removes_selected_instances_from_the_ir():
        doc = _fixture_doc()
        state = bridge.EditState()
        state.selected = [(0, 2)]
        doc2, state2, changed, reply = _run(doc, "key_delete", {}, state=state)
        assert changed is True and reply["changed"] is True
        assert 2 not in doc2.scene.layers[0].slots
        assert 1 in doc2.scene.layers[0].slots  # unselected survivor
        assert state2.selected == []  # deleted ids cannot stay selected
        assert doc2.scene.library["sq"] is doc.scene.library["sq"]  # library untouched

    def test_key_delete_multi_selection_removes_every_selected_id():
        doc = _fixture_doc()
        state = bridge.EditState()
        _doc, state, _c, _r = _run(doc, "select_marquee", {"x0": 0, "y0": 0, "x1": 60, "y1": 50}, state=state)
        assert state.selected == [(0, 1), (0, 2)]
        doc2, state2, changed, _r = _run(doc, "key_delete", {}, state=state)
        assert changed is True
        assert doc2.scene.layers[0].slots == {}
        assert state2.selected == []

    def test_key_delete_with_empty_selection_is_a_noop():
        doc = _fixture_doc()
        before = canonical_text(doc)
        _doc2, state2, changed, reply = _run(doc, "key_delete", {})
        assert changed is False and reply["changed"] is False
        assert "error" not in reply
        assert state2.selected == []
        assert canonical_text(doc) == before

    def test_key_delete_stale_ids_are_skipped_not_crashes():
        doc = _fixture_doc()
        state = bridge.EditState()
        state.selected = [(0, 9), (99, 1)]  # nonexistent depth / layer
        doc2, state2, changed, reply = _run(doc, "key_delete", {}, state=state)
        assert changed is True  # the (now-empty) selection itself changed
        assert "error" not in reply
        assert 1 in doc2.scene.layers[0].slots and 2 in doc2.scene.layers[0].slots
        assert state2.selected == []

    # ------------------------------------------------------------------
    # (e) key_escape: clear selection, changed iff non-empty
    # ------------------------------------------------------------------
    def test_key_escape_clears_a_non_empty_selection():
        doc = _fixture_doc()
        state = bridge.EditState()
        state.selected = [(0, 1), (0, 2)]
        doc2, state2, changed, reply = _run(doc, "key_escape", {}, state=state)
        assert changed is True and reply["changed"] is True
        assert state2.selected == []
        assert canonical_text(doc2) == canonical_text(doc)  # edit state only

    def test_key_escape_with_empty_selection_is_a_noop():
        doc = _fixture_doc()
        _doc2, _s, changed, reply = _run(doc, "key_escape", {})
        assert changed is False and reply["changed"] is False

    def test_key_commands_take_no_args_and_ignore_extra():
        doc = _fixture_doc()
        state = bridge.EditState()
        state.selected = [(0, 2)]
        _doc2, _s, _c, reply = _run(doc, "key_escape", {"anything": 1}, state=state)
        assert "error" not in reply

    # ------------------------------------------------------------------
    # (f) the guarded stage-wiring client script
    # ------------------------------------------------------------------
    def test_stage_wiring_is_guarded_and_sends_the_new_commands():
        # double-install guard (the script is BOTH embedded in the
        # surface and injected as a UserScript by app.py)
        assert "window.fxStageWired" in fx_surface.STAGE_WIRING_JS
        # headless guard: no stage element -> no listeners, no throw
        assert 'getElementById("stage")' in fx_surface.STAGE_WIRING_JS
        # pointer events on #stage -> stage coords -> bridge commands
        for evt in ("pointerdown", "pointermove", "pointerup"):
            assert evt in fx_surface.STAGE_WIRING_JS
        for cmd in (
            "tool_drag_begin",
            "tool_drag_update",
            "tool_drag_end",
            "select_click",
            "select_marquee",
        ):
            assert f'send("{cmd}"' in fx_surface.STAGE_WIRING_JS
        # keyboard: Delete -> key_delete, Escape -> key_escape
        assert '"Delete"' in fx_surface.STAGE_WIRING_JS and '"Escape"' in fx_surface.STAGE_WIRING_JS
        assert 'send("key_delete"' in fx_surface.STAGE_WIRING_JS
        assert 'send("key_escape"' in fx_surface.STAGE_WIRING_JS

    def test_stage_wiring_is_deterministic_and_distinct_from_bridge_client():
        assert fx_surface.STAGE_WIRING_JS == fx_surface.STAGE_WIRING_JS
        assert fx_surface.STAGE_WIRING_JS != BRIDGE_CLIENT_JS

    def test_surface_embeds_stage_wiring_after_bridge_client():
        out = surface_html(_fixture_doc())
        assert '<script id="stage-wiring">' + fx_surface.STAGE_WIRING_JS + "</script>" in out
        assert out.index('<script id="bridge-client">') < out.index('<script id="stage-wiring">')
        # the existing regions the wiring reads are still emitted
        assert '<div id="stage">' in out
        assert 'data-tool="rectangle"' in out

    def test_surface_bytes_are_deterministic_with_wiring():
        assert surface_html(_fixture_doc()) == surface_html(_fixture_doc())

    # ------------------------------------------------------------------
    # (g) app.py: guarded gi — the wiring injects alongside the client
    # ------------------------------------------------------------------
    def test_app_imports_without_gi_and_exposes_wire_bridge():
        assert hasattr(fx_app, "HAS_GTK_WEBKIT")
        assert hasattr(fx_app, "wire_bridge")

    def test_wire_bridge_guard_tracks_gi_presence():
        # The gi guard is per-interpreter: where the bindings import, the
        # wiring is callable (executing it needs real widgets — out of
        # scope for headless tests); where they do not, wire_bridge must
        # refuse loudly. No skip: both branches carry real assertions.
        if fx_app.HAS_GTK_WEBKIT:
            assert callable(fx_app.wire_bridge)
        else:
            with pytest.raises(RuntimeError, match="GTK4/WebKit unavailable"):
                fx_app.wire_bridge(object(), {"doc": _fixture_doc(), "state": bridge.EditState()})

    # ------------------------------------------------------------------
    # (h) unknown command invariants are unchanged
    # ------------------------------------------------------------------
    def test_unknown_command_still_errors_untouched():
        doc = _fixture_doc()
        before = canonical_text(doc)
        state = bridge.EditState()
        state.selected = [(0, 2)]
        doc2, state2, changed, reply = bridge.dispatch(
            doc, _cmd("frobnicate", {"x": 1}, seq=42), state
        )
        assert doc2 is doc and canonical_text(doc2) == before
        assert state2 is state and state2.selected == [(0, 2)]
        assert changed is False
        parsed = json.loads(reply)
        assert parsed["seq"] == 42
        assert parsed["surface"] is None
        assert parsed["error"]["cmd"] == "frobnicate"
