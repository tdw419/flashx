"""rung012 — WebKit JS<->Python bridge + live re-render loop: golden tests.

Covers: decode/encode round trips, BridgeError classes (unknown cmd /
bad args / malformed JSON), full dispatch-table coverage (every handler
mutates the IR exactly as its model module dictates, on a fixed fixture
doc), the unknown-command no-mutation invariant, the error reply shape,
app.py import without gi (guarded wiring), and the guarded bridge client
script inside the emitted surface.

RED-LEG IDIOM (binding): the negative leg branches on the new module —
a bare import of a not-yet-existing module would be a collection error
(rc=2), which the verifier refuses. Real protocol tests run only when
flashx_shell.bridge exists.

SELECTION/EDIT-STATE CONTRACT: selection and active-tool live OUTSIDE
the Document (EditState); selection handlers DELEGATE to rung005's
flashx_shell.selection.Selection — the tests pin delegation by comparing
bridge results against direct Selection calls, never a parallel scheme.
"""

import importlib.util
import json

import pytest

HAS_BR = importlib.util.find_spec("flashx_shell.bridge") is not None

if not HAS_BR:

    def test_bridge_red_leg():
        assert False, "flashx_shell.bridge not implemented yet (RED leg)"

else:

    import hashlib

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
    from flashx_ir.persistence import canonical_text, load as fx_load
    from flashx_shell import app as fx_app
    from flashx_shell import bridge
    from flashx_shell.selection import Selection
    from flashx_shell.surface import BRIDGE_CLIENT_JS, surface_html
    from flashx_shell.tools import TOOLS

    # ------------------------------------------------------------------
    # Fixture: two layers; l0 carries two overlapping 100x100 squares
    # (depth 1 at x=0, depth 2 at x=50 — topmost = depth 2); l1 is empty.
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
            scene=Scene(library={"sq": sym}, layers=[Layer("l0"), Layer("l1")]),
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

    # ------------------------------------------------------------------
    # (a) decode: wire-format golden legs
    # ------------------------------------------------------------------
    def test_decode_well_formed_message():
        command = bridge.decode('{"cmd": "tool_select", "args": {"name": "oval"}, "seq": 7}')
        assert command.cmd == "tool_select"
        assert command.args == {"name": "oval"}
        assert command.seq == 7

    def test_decode_defaults_and_bytes_payload():
        command = bridge.decode('{"cmd": "tl_scrub", "seq": 2}')
        assert command.args == {}
        raw = json.dumps({"cmd": "tl_scrub", "seq": 3}).encode("utf-8")
        assert bridge.decode(raw).seq == 3

    def test_decode_malformed_json_raises_named_bridge_error():
        with pytest.raises(bridge.BridgeError) as exc:
            bridge.decode('{"cmd": ')
        assert isinstance(exc.value, ValueError)
        assert exc.value.name

    def test_decode_non_object_message_raises():
        with pytest.raises(bridge.BridgeError):
            bridge.decode("[1, 2, 3]")

    def test_decode_missing_cmd_raises():
        with pytest.raises(bridge.BridgeError):
            bridge.decode('{"args": {}, "seq": 1}')

    def test_decode_bad_args_raises_with_offending_name():
        with pytest.raises(bridge.BridgeError) as exc:
            bridge.decode('{"cmd": "select_click", "args": [1], "seq": 1}')
        assert exc.value.name == "select_click"

    def test_decode_bad_seq_raises_with_offending_name():
        with pytest.raises(bridge.BridgeError) as exc:
            bridge.decode('{"cmd": "tl_scrub", "args": {}, "seq": "one"}')
        assert exc.value.name == "tl_scrub"

    def test_bridge_error_carries_name_and_message():
        err = bridge.BridgeError("frobnicate", "unknown command: frobnicate")
        assert isinstance(err, ValueError)
        assert err.name == "frobnicate"
        assert err.message == "unknown command: frobnicate"

    # ------------------------------------------------------------------
    # (b) encode_reply: envelope shape + decode/encode round trip
    # ------------------------------------------------------------------
    def test_encode_reply_envelope_shape():
        doc = _fixture_doc()
        reply = json.loads(bridge.encode_reply(doc, "<surface>", 4, changed=True))
        assert set(reply) == {"seq", "changed", "state", "surface"}
        assert reply["seq"] == 4
        assert reply["changed"] is True
        assert reply["surface"] == "<surface>"
        # state is the doc-json: the canonical format envelope
        assert reply["state"]["format"] == "flashx-json"
        assert reply["state"]["document"]["stage_width"] == 200

    def test_decode_dispatch_encode_round_trip_seq():
        doc = _fixture_doc()
        command = bridge.decode('{"cmd": "tool_select", "args": {"name": "oval"}, "seq": 9}')
        _doc2, state2, _changed, reply = bridge.dispatch(doc, command, bridge.EditState())
        parsed = json.loads(reply)
        assert parsed["seq"] == command.seq == 9
        assert parsed["changed"] is True
        assert state2.active_tool == "oval"
        assert "<html>" in parsed["surface"]

    # ------------------------------------------------------------------
    # (c) dispatch: unknown command NO-MUTATION invariant + error shape
    # ------------------------------------------------------------------
    def test_unknown_command_leaves_doc_and_state_unchanged():
        doc = _fixture_doc()
        state = bridge.EditState()
        state.selected = [(0, 2)]
        before = canonical_text(doc)
        doc2, state2, changed, reply = bridge.dispatch(
            doc, _cmd("frobnicate", {"x": 1}, seq=42), state
        )
        assert doc2 is doc
        assert canonical_text(doc2) == before
        assert state2 is state and state2.selected == [(0, 2)]
        assert changed is False
        reply = json.loads(reply)
        assert reply["seq"] == 42
        assert reply["changed"] is False
        assert reply["surface"] is None
        assert reply["error"]["cmd"] == "frobnicate"
        assert "unknown command" in reply["error"]["message"]

    def test_bad_args_error_reply_keeps_doc_unchanged():
        doc = _fixture_doc()
        before = canonical_text(doc)
        _doc2, _state2, changed, reply = _run(doc, "tl_insert_frame", {"layer": 0, "frame": "two"})
        assert changed is False and reply["error"]["cmd"] == "tl_insert_frame"
        assert canonical_text(doc) == before

    def test_failing_handler_leaves_doc_unchanged():
        doc = _fixture_doc()
        before = canonical_text(doc)
        _doc2, _state2, changed, reply = _run(doc, "doc_load", {"path": "/nonexistent/x.flashx"})
        assert changed is False and reply["error"]["cmd"] == "doc_load"
        assert canonical_text(doc) == before

    # ------------------------------------------------------------------
    # (d) tool_select (rung006 TOOLS)
    # ------------------------------------------------------------------
    def test_tool_select_changes_edit_state():
        doc = _fixture_doc()
        doc2, state2, changed, reply = _run(doc, "tool_select", {"name": "oval"})
        assert state2.active_tool == "oval"
        assert changed is True and reply["changed"] is True
        assert doc2 is doc and canonical_text(doc2) == canonical_text(_fixture_doc())

    def test_tool_select_same_tool_is_no_change():
        doc = _fixture_doc()
        _doc2, _state2, changed, _reply = _run(doc, "tool_select", {"name": "selection"})
        assert changed is False

    def test_tool_select_unknown_tool_is_error():
        doc = _fixture_doc()
        before = canonical_text(doc)
        _doc2, state2, changed, reply = _run(doc, "tool_select", {"name": "eraser"})
        assert changed is False and reply["error"]["cmd"] == "tool_select"
        assert state2.active_tool == "selection"
        assert canonical_text(doc) == before

    def test_tool_roster_is_the_rung006_tools():
        for tool in TOOLS:
            doc = _fixture_doc()
            _doc2, state2, changed, _reply = _run(doc, "tool_select", {"name": tool})
            assert changed == (tool != "selection")
            assert state2.active_tool == tool

    # ------------------------------------------------------------------
    # (e) select_click / select_marquee — delegate to rung005 Selection,
    # edit state only, the IR is NEVER touched (canonical bytes unchanged)
    # ------------------------------------------------------------------
    def _assert_doc_untouched(doc, before=None):
        if before is None:
            before = canonical_text(_fixture_doc())
        assert canonical_text(doc) == before

    def test_select_click_topmost_hit_selects():
        doc = _fixture_doc()
        doc2, state2, changed, reply = _run(doc, "select_click", {"x": 75, "y": 50})
        assert state2.selected == [(0, 2)]
        assert changed is True and reply["changed"] is True
        _assert_doc_untouched(doc2)

    def test_select_click_empty_area_with_empty_selection_is_noop():
        doc = _fixture_doc()
        _doc2, state2, changed, reply = _run(doc, "select_click", {"x": 180, "y": 80})
        assert state2.selected == []
        assert changed is False and reply["changed"] is False

    def test_select_click_empty_area_clears_existing_selection():
        doc = _fixture_doc()
        state = bridge.EditState()
        state.selected = [(0, 1)]
        _doc2, state2, changed, _reply = _run(
            doc, "select_click", {"x": 180, "y": 80}, state=state
        )
        assert state2.selected == []
        assert changed is True

    def test_select_click_same_instance_twice_is_no_change():
        doc = _fixture_doc()
        state = bridge.EditState()
        state.selected = [(0, 2)]
        _doc2, _state2, changed, _reply = _run(
            doc, "select_click", {"x": 75, "y": 50}, state=state
        )
        assert changed is False

    def test_select_shift_click_toggles_preserving_first_selected_order():
        doc = _fixture_doc()
        _doc2, state2, changed, _reply = _run(doc, "select_click", {"x": 75, "y": 50})
        assert state2.selected == [(0, 2)]
        _doc2, state2, changed, _reply = _run(
            doc, "select_click", {"x": 10, "y": 10, "shift": True}, state=state2
        )
        assert state2.selected == [(0, 2), (0, 1)]
        assert changed is True
        # toggling the first-selected item off keeps the remaining order
        _doc2, state2, changed, _reply = _run(
            doc, "select_click", {"x": 75, "y": 50, "shift": True}, state=state2
        )
        assert state2.selected == [(0, 1)]
        assert changed is True

    def test_select_shift_click_empty_area_toggles_nothing():
        doc = _fixture_doc()
        state = bridge.EditState()
        state.selected = [(0, 1)]
        _doc2, state2, changed, reply = _run(
            doc, "select_click", {"x": 180, "y": 80, "shift": True}, state=state
        )
        assert state2.selected == [(0, 1)]
        assert changed is False and reply["changed"] is False

    def test_select_marquee_stage_order_not_click_order():
        doc = _fixture_doc()
        _doc2, state2, changed, _reply = _run(
            doc, "select_marquee", {"x0": 0, "y0": 0, "x1": 60, "y1": 50}
        )
        assert state2.selected == [(0, 1), (0, 2)]
        assert changed is True

    def test_select_marquee_same_rect_twice_is_no_change():
        doc = _fixture_doc()
        _doc2, state2, changed, _reply = _run(
            doc, "select_marquee", {"x0": 60, "y0": 50, "x1": 0, "y1": 0}
        )
        assert state2.selected == [(0, 1), (0, 2)]  # normalized rect
        assert changed is True
        _doc2, _state2, changed, _reply = _run(
            doc, "select_marquee", {"x0": 0, "y0": 0, "x1": 60, "y1": 50}, state=state2
        )
        assert changed is False

    def test_selection_handlers_delegate_to_rung005_selection():
        doc = _fixture_doc()
        # the bridge result must equal a direct rung005 Selection result
        direct = Selection(doc)
        direct.click(10, 10)
        _doc2, state2, _changed, _reply = _run(doc, "select_click", {"x": 10, "y": 10})
        assert state2.selected == [(0, 1)]
        assert state2.selected == [tuple(i) for i in direct.selected_ids]

    def test_selection_is_edit_state_not_ir_state():
        doc = _fixture_doc()
        state = bridge.EditState()
        assert state.active_tool == "selection"
        assert state.selected == []
        assert not hasattr(doc, "selected")
        before = canonical_text(doc)
        _doc2, state2, _changed, _reply = _run(doc, "select_click", {"x": 75, "y": 50}, state=state)
        assert canonical_text(doc) == before  # selection never mutates the IR
        assert state2.selected == [(0, 2)]

    def test_surface_args_expose_selection_and_active_tool():
        doc = _fixture_doc()
        state = bridge.EditState()
        assert bridge.surface_args(doc, state)["selection"] is None  # null when empty
        state.selected = [(0, 2)]
        state.active_tool = "oval"
        kwargs = bridge.surface_args(doc, state)
        assert kwargs["selection"].selected_ids == [(0, 2)]
        assert kwargs["active_tool"] == "oval"
        # the emitted selection-data JSON carries the tuples as [li, depth]
        payload = json.loads(
            surface_html(doc, **kwargs)
            .split('<script id="selection-data" type="application/json">')[1]
            .split("</script>")[0]
        )
        assert payload["selection"] == [[0, 2]]
        assert json.loads(
            surface_html(doc).split('<script id="selection-data" type="application/json">')[1]
            .split("</script>")[0]
        )["selection"] is None

    # ------------------------------------------------------------------
    # (f) prop_commit (rung005/009 commit rules)
    # ------------------------------------------------------------------
    def test_prop_commit_enter_mutates_document_level_field():
        doc = _fixture_doc()
        doc2, _state2, changed, reply = _run(
            doc, "prop_commit", {"field": "stage-width", "value": "480", "key": "enter"}
        )
        assert doc2.stage_width == 480
        assert changed is True and reply["changed"] is True
        assert reply["surface"] is not None and "<html>" in reply["surface"]

    def test_prop_commit_focus_out_no_edit_is_noop():
        doc = _fixture_doc()
        _doc2, _state2, changed, reply = _run(
            doc, "prop_commit", {"field": "stage-width", "value": "200", "key": "focus-out"}
        )
        assert changed is False and reply["changed"] is False

    def test_prop_commit_unknown_key_is_error():
        doc = _fixture_doc()
        before = canonical_text(doc)
        _doc2, _state2, changed, reply = _run(
            doc, "prop_commit", {"field": "stage-width", "value": "480", "key": "escape"}
        )
        assert changed is False and reply["error"]["cmd"] == "prop_commit"
        assert canonical_text(doc) == before

    def test_prop_commit_on_selection_targets_the_instance():
        doc = _fixture_doc()
        state = bridge.EditState()
        state.selected = [(0, 1)]
        # placed-instance bbox geometry is derived — panels refuses to
        # invent scaling state, so the commit is a noop event
        _doc2, _state2, changed, _reply = _run(
            doc, "prop_commit", {"field": "width", "value": "30", "key": "enter"}, state=state
        )
        assert changed is False
        assert canonical_text(doc) == canonical_text(_fixture_doc())

    # ------------------------------------------------------------------
    # (g) timeline handlers (rung007 grammar through the public API)
    # ------------------------------------------------------------------
    def test_tl_add_layer_appends_above_stack_with_flash_numbering():
        doc = _fixture_doc()
        doc2, _state2, changed, _reply = _run(doc, "tl_add_layer", {})
        # rung007 add_layer names with the smallest-UNUSED suffix (l0/l1 taken)
        assert [l.name for l in doc2.scene.layers] == ["l0", "l1", "Layer 1"]
        assert changed is True

    def test_tl_add_layer_named():
        doc = _fixture_doc()
        doc2, _state2, changed, _reply = _run(doc, "tl_add_layer", {"name": "fx"})
        assert doc2.scene.layers[-1].name == "fx"
        assert changed is True

    def test_tl_add_layer_bad_name_is_error():
        doc = _fixture_doc()
        before = canonical_text(doc)
        _doc2, _state2, changed, reply = _run(doc, "tl_add_layer", {"name": ""})
        assert changed is False and reply["error"]["cmd"] == "tl_add_layer"
        assert canonical_text(doc) == before

    def test_tl_delete_layer_and_last_layer_refusal():
        doc = _fixture_doc()
        doc2, _state2, changed, _reply = _run(doc, "tl_delete_layer", {"layer": 1})
        assert [l.name for l in doc2.scene.layers] == ["l0"]
        assert changed is True
        single = Document()
        _doc2, _state2, changed, reply = _run(single, "tl_delete_layer", {"layer": 0})
        assert changed is False and reply["error"]["cmd"] == "tl_delete_layer"
        assert len(single.scene.layers) == 0  # untouched (Document() default: zero layers)

    def test_tl_rename_layer_and_same_name_no_change():
        doc = _fixture_doc()
        doc2, _state2, changed, _reply = _run(doc, "tl_rename_layer", {"layer": 0, "name": "bg"})
        assert doc2.scene.layers[0].name == "bg"
        assert changed is True
        _doc2, _state2, changed, _reply = _run(
            doc2, "tl_rename_layer", {"layer": 0, "name": "bg"}
        )
        assert changed is False

    def test_tl_set_visible_and_locked_flags():
        doc = _fixture_doc()
        doc2, _state2, changed, _reply = _run(doc, "tl_set_visible", {"layer": 1, "visible": False})
        assert doc2.scene.layers[1].visible is False
        assert changed is True
        _doc2, _state2, changed, _reply = _run(
            doc2, "tl_set_visible", {"layer": 1, "visible": False}
        )
        assert changed is False
        doc2, _state2, changed, _reply = _run(doc2, "tl_set_locked", {"layer": 0, "locked": True})
        assert doc2.scene.layers[0].locked is True
        assert changed is True
        _doc2, _state2, changed, _reply = _run(doc2, "tl_set_locked", {"layer": 0, "locked": True})
        assert changed is False

    def test_tl_insert_frame_extends_and_is_idempotent():
        doc = _fixture_doc()
        doc2, _state2, changed, _reply = _run(doc, "tl_insert_frame", {"layer": 0, "frame": 7})
        assert doc2.scene.layers[0].timeline.frame_count == 7
        assert changed is True
        _doc2, _state2, changed, _reply = _run(
            doc2, "tl_insert_frame", {"layer": 0, "frame": 7}
        )
        assert doc2.scene.layers[0].timeline.frame_count == 7
        assert changed is False

    def test_tl_insert_keyframe_copies_previous_content_and_is_idempotent():
        doc = _fixture_doc()
        # give layer l0 CONTENT at KF0: a shape copy of the sq symbol's
        # frame-0 shape (the fixture's instances live in depth slots, and
        # F6 copies KEYFRAME content, not depth slots)
        src_shape = doc.scene.library["sq"].timeline.keyframes[0].shapes[0]
        doc.scene.layers[0].timeline.keyframes.append(
            Keyframe(index=0, shapes=[type(src_shape).from_dict(src_shape.to_dict())])
        )
        # extend first: F6 needs the duration to cover the frame
        _doc2, _state2, _c, _r = _run(doc, "tl_insert_frame", {"layer": 0, "frame": 5})
        doc2, _state2, changed, _reply = _run(doc, "tl_insert_keyframe", {"layer": 0, "frame": 3})
        kf = [k for k in doc2.scene.layers[0].timeline.keyframes if k.index == 2]
        assert len(kf) == 1
        # F6 copy-previous: the new keyframe carries a DEEP COPY of KF0's shape
        assert kf[0].shapes[0].fill.to_dict() == {"r": 0, "g": 128, "b": 255, "a": 255}
        assert kf[0].shapes[0] is not doc.scene.layers[0].timeline.keyframes[0].shapes[0]
        assert changed is True
        _doc2, _state2, changed, _reply = _run(
            doc2, "tl_insert_keyframe", {"layer": 0, "frame": 3}
        )
        assert changed is False
        assert len([k for k in doc2.scene.layers[0].timeline.keyframes if k.index == 2]) == 1

    def test_tl_insert_blank_keyframe_is_blank_and_idempotent():
        doc = _fixture_doc()
        _doc2, _state2, _c, _r = _run(doc, "tl_insert_frame", {"layer": 0, "frame": 5})
        doc2, _state2, changed, _reply = _run(
            doc, "tl_insert_blank_keyframe", {"layer": 0, "frame": 4}
        )
        kf = [k for k in doc2.scene.layers[0].timeline.keyframes if k.index == 3]
        assert len(kf) == 1 and kf[0].blank is True and kf[0].shapes == []
        assert changed is True
        _doc2, _state2, changed, _reply = _run(
            doc2, "tl_insert_blank_keyframe", {"layer": 0, "frame": 4}
        )
        assert changed is False

    def test_tl_keyframe_beyond_duration_is_error_untouched_doc():
        doc = _fixture_doc()
        before = canonical_text(doc)
        _doc2, _state2, changed, reply = _run(doc, "tl_insert_keyframe", {"layer": 0, "frame": 9})
        assert changed is False and reply["error"]["cmd"] == "tl_insert_keyframe"
        assert canonical_text(doc) == before

    def test_tl_scrub_is_a_query_never_mutates():
        doc = _fixture_doc()
        before = canonical_text(doc)
        _doc2, _state2, changed, _reply = _run(doc, "tl_scrub", {"frame": 3})
        assert changed is False
        assert canonical_text(doc) == before
        _doc2, _state2, changed, reply = _run(doc, "tl_scrub", {"frame": 0})
        assert changed is False and reply["error"]["cmd"] == "tl_scrub"

    # ------------------------------------------------------------------
    # (h) mixer + swatches (rung009 panels)
    # ------------------------------------------------------------------
    def test_mixer_set_rgb_clamps_and_flags_changes():
        doc = _fixture_doc()
        _doc2, state2, changed, _reply = _run(
            doc, "mixer_set_rgb", {"r": 300, "g": -5, "b": 128}
        )
        assert (state2.mixer["r"], state2.mixer["g"], state2.mixer["b"]) == (255, 0, 128)
        assert changed is True
        # same-value write on the SAME EditState is NOT a change
        _doc2, _state2, changed, _reply = _run(
            doc, "mixer_set_rgb", {"r": 255, "g": 0, "b": 128}, state=state2
        )
        assert changed is False  # same-value write is NOT a change

    def test_mixer_set_alpha_clamps():
        doc = _fixture_doc()
        _doc2, state2, changed, _reply = _run(doc, "mixer_set_alpha", {"alpha": 150})
        # 150 clamps onto the existing default 100 -> edit state unchanged
        assert state2.mixer["alpha"] == 100 and changed is False
        _doc2, state2, changed, _reply = _run(
            doc, "mixer_set_alpha", {"alpha": 0}, state=state2
        )
        assert state2.mixer["alpha"] == 0 and changed is True
        _doc2, _state2, changed, _reply = _run(
            doc, "mixer_set_alpha", {"alpha": 0}, state=state2
        )
        assert changed is False

    def test_swatch_pick_applies_grid_color_to_active_well():
        doc = _fixture_doc()
        _doc2, state2, changed, _reply = _run(
            doc, "swatch_pick", {"row": 2, "col": 3, "well": "stroke"}
        )
        # measured against the LANDED rung009 ramp formula: swatch_at(2, 3) == #6c6633
        assert (state2.mixer["r"], state2.mixer["g"], state2.mixer["b"]) == (0x6C, 0x66, 0x33)
        assert state2.mixer["active_well"] == "stroke"
        assert changed is True
        # same-value write on the SAME EditState is NOT a change
        _doc2, _state2, changed, _reply = _run(
            doc, "swatch_pick", {"row": 2, "col": 3, "well": "stroke"}, state=state2
        )
        assert changed is False

    def test_swatch_pick_outside_grid_is_error():
        doc = _fixture_doc()
        _doc2, _state2, changed, reply = _run(doc, "swatch_pick", {"row": 6, "col": 0})
        assert changed is False and reply["error"]["cmd"] == "swatch_pick"
        _doc2, _state2, changed, reply = _run(doc, "swatch_pick", {"row": 0, "col": 8})
        assert changed is False and reply["error"]["cmd"] == "swatch_pick"

    # ------------------------------------------------------------------
    # (i) doc_save / doc_load (rung010 persistence)
    # ------------------------------------------------------------------
    def test_doc_save_then_doc_load_round_trip(tmp_path):
        doc = _fixture_doc()
        _run(doc, "tl_rename_layer", {"layer": 0, "name": "saved"})
        path = str(tmp_path / "bridge.flashx")
        _doc2, _state2, changed, _reply = _run(doc, "doc_save", {"path": path})
        assert changed is False  # saving does not mutate the IR
        loaded = fx_load(path)
        assert [l.name for l in loaded.scene.layers] == ["saved", "l1"]
        fresh = _fixture_doc()
        doc2, _state2, changed, _reply = _run(fresh, "doc_load", {"path": path})
        assert doc2 is not fresh
        assert [l.name for l in doc2.scene.layers] == ["saved", "l1"]
        assert changed is True

    def test_doc_load_bad_path_is_error_reply(tmp_path):
        doc = _fixture_doc()
        before = canonical_text(doc)
        _doc2, _state2, changed, reply = _run(
            doc, "doc_load", {"path": str(tmp_path / "missing.flashx")}
        )
        assert changed is False and reply["error"]["cmd"] == "doc_load"
        assert canonical_text(doc) == before

    # ------------------------------------------------------------------
    # (j) app.py: guarded gi — imports without gi; wiring is RuntimeError'd
    # ------------------------------------------------------------------
    def test_app_imports_without_gi():
        mod = importlib.import_module("flashx_shell.app")
        assert hasattr(mod, "wire_bridge")
        assert hasattr(mod, "HAS_GTK_WEBKIT")
        assert hasattr(mod, "build_window")
        assert hasattr(mod, "main")

    def test_wire_bridge_guarded_without_gi():
        if fx_app.HAS_GTK_WEBKIT:
            pytest.skip("gi present on this interpreter; the guard is dormant")
        with pytest.raises(RuntimeError, match="GTK4/WebKit unavailable"):
            fx_app.wire_bridge(object(), {"doc": _fixture_doc(), "state": bridge.EditState()})

    # ------------------------------------------------------------------
    # (k) surface: the guarded bridge client script
    # ------------------------------------------------------------------
    def test_client_script_defines_guarded_send_command():
        assert "function sendCommand(cmd, args)" in BRIDGE_CLIENT_JS
        assert "window.sendCommand = sendCommand;" in BRIDGE_CLIENT_JS
        assert "window.webkit.messageHandlers.flashx" in BRIDGE_CLIENT_JS
        assert "postMessage" in BRIDGE_CLIENT_JS
        # seq counter + the non-WebKit no-op logger guard
        assert "fxSendSeq" in BRIDGE_CLIENT_JS
        assert "no bridge handler" in BRIDGE_CLIENT_JS
        assert "return null;" in BRIDGE_CLIENT_JS

    def test_surface_contains_bridge_client_and_data_attributes():
        out = surface_html(_fixture_doc())
        assert '<script id="bridge-client">' + BRIDGE_CLIENT_JS + "</script>" in out
        assert "window.sendCommand = sendCommand;" in out
        # the region data the client reads (already emitted by prior rungs)
        assert 'data-tool="selection"' in out
        assert 'data-frame="' in out
        assert 'data-row="0" data-col="0"' in out

    def test_client_script_bytes_are_deterministic_and_distinct_inputs_distinct():
        assert surface_html(_fixture_doc()) == surface_html(_fixture_doc())
        doc = _fixture_doc()
        changed_surface = None
        pre_rename_surface = surface_html(doc)
        doc2, _state2, changed, reply = _run(doc, "tl_rename_layer", {"layer": 0, "name": "renamed"})
        assert changed is True
        # the reply's re-emitted surface carries the rename + the client script
        assert reply["surface"] != pre_rename_surface
        assert 'data-layer="renamed"' in reply["surface"]
        changed_surface = reply["surface"]
        assert changed_surface is not None and changed_surface.endswith("\n")

    def test_reply_surface_hash_differs_for_changed_doc():
        doc = _fixture_doc()
        _doc2, _state2, changed, reply = _run(doc, "tl_add_layer", {}, seq=5)
        assert changed is True
        h1 = hashlib.sha256(reply["surface"].encode("utf-8")).hexdigest()
        doc3, _state2, changed, reply2 = _run(_fixture_doc(), "tl_add_layer", {"name": "zz"}, seq=6)
        assert changed is True
        h2 = hashlib.sha256(reply2["surface"].encode("utf-8")).hexdigest()
        assert h1 != h2
