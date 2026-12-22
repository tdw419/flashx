"""rung015 — timeline wiring: headless dispatch tests + client-script pins.

The rung012 bridge ALREADY SHIPPED the tl_* handlers; this rung is WIRING
ONLY. Covers:

- layer op sequences through the bridge dispatch path (rung007 semantics:
  default Flash numbering, delete refusal, gate flags, same-value writes
  are NOT changes);
- frame ops through the bridge dispatch path (F5 extends duration
  idempotently, F6 copies previous content, F7 blanks; keyframe beyond
  duration is refused);
- tl_scrub EXACTLY as rung012 shipped it: a QUERY — validates the frame
  through the rung007 public API (timeline.playhead_scrub), always
  returns changed=False (no surface reload), never mutates the Document;
- the JS-side playback loop: the server stays loop-free (the dispatch
  table gains NO playback commands), the loop is a setInterval sending
  tl_scrub over 1..#timeline-bar's data-duration, and a full playback
  sweep leaves the Document bytes unchanged;
- the guarded timeline client script (TIMELINE_WIRING_JS): embedded in
  the emitted surface after the stage wiring, injected by app.py
  alongside it (rung014 pattern), guarded on webkit presence and a
  double-install flag, and the emitted timeline bar / layer-row
  attributes the client reads.

RED-LEG IDIOM (binding): the file imports the wiring module (surface)
behind a find_spec guard, and every rung015 test gates on the wiring
being present via runtime attribute access — on the pre-implementation
HEAD the file IMPORTS cleanly and exactly these new tests FAIL (rc=1
shape, zero collection errors), never rc=2. rung015-only names
(TIMELINE_WIRING_JS, the emitted bar/rows) are RUNTIME attribute
accesses, never import statements.

No test-suppression calls anywhere (no skip markers, no skip calls):
environment-dependent behavior (the gi bindings) is a two-branch
conditional with real assertions in each branch.
"""

import importlib.util
import inspect
import json

import pytest

HAS_SURFACE = importlib.util.find_spec("flashx_shell.surface") is not None

if not HAS_SURFACE:

    def test_timeline_wiring_red_leg():
        _require_wiring()
        assert False, "flashx_shell.surface not importable (RED leg)"

else:

    from flashx_ir import Document, Keyframe, Layer, Timeline
    from flashx_ir.persistence import canonical_text
    from flashx_shell import app as fx_app
    from flashx_shell import bridge
    # rung015-only names must be RUNTIME attribute accesses, never
    # import statements — a missing name must fail rc=1 (RED leg), not
    # rc=2 (collection error on unpatched HEAD).
    from flashx_shell import surface as fx_surface

    def _require_wiring():
        """The rung015 gate: every test below asserts the wiring is
        implemented first, so on the pre-implementation HEAD each new
        test fails as an assertion (rc=1), not a collection error."""
        assert hasattr(fx_surface, "TIMELINE_WIRING_JS"), (
            "rung015 timeline wiring missing from surface.py (RED leg)"
        )

    # The EXACT command set rung012 shipped (rung014's five included) —
    # rung015 is wiring only, so the dispatch table must not grow.
    RUNG012_COMMANDS = {
        "tool_select",
        "select_click",
        "select_marquee",
        "prop_commit",
        "tl_add_layer",
        "tl_delete_layer",
        "tl_rename_layer",
        "tl_set_visible",
        "tl_set_locked",
        "tl_insert_frame",
        "tl_insert_keyframe",
        "tl_insert_blank_keyframe",
        "tl_scrub",
        "mixer_set_rgb",
        "mixer_set_alpha",
        "swatch_pick",
        "doc_save",
        "doc_load",
        # rung016: the live panel commit wiring adds exactly two bridge
        # commands — the fill/stroke well toggle and the Export-SVG action
        # (the ticket contract; the rung012 handlers stay untouched).
        "well_select",
        "export_svg",
        "tool_drag_begin",
        "tool_drag_update",
        "tool_drag_end",
        "key_delete",
        "key_escape",
        # rung038: the live budget capacity indicator adds exactly ONE
        # bridge command — the locked-contract "budget" read (ticket
        # contract; every rung012 handler stays untouched).
        "budget",
        # rung039: one-click Export -> .rts.png + the live ASCII preview
        # hook add exactly TWO bridge commands — the locked-contract
        # "export_rts" pipeline and "preview_ascii" read (ticket
        # contract; every rung012 handler stays untouched).
        "export_rts",
        "preview_ascii",
    }

    # ------------------------------------------------------------------
    # Fixtures + dispatch helpers (the bridge path: decode -> dispatch,
    # exactly what the page's sendCommand produces)
    # ------------------------------------------------------------------
    def _doc_layer(name="Layer 1", frame_count=1, keyframes=None):
        layer = Layer(name=name)
        if frame_count != 1 or keyframes is not None:
            layer.timeline = Timeline(
                frame_count=frame_count,
                keyframes=keyframes if keyframes is not None else [],
            )
        return layer

    def _cmd(name, args=None, seq=1):
        return bridge.Command(name, args or {}, seq)

    def _run(doc, name, args=None, seq=1, state=None):
        st = state if state is not None else bridge.EditState()
        doc2, st2, changed, reply = bridge.dispatch(doc, _cmd(name, args, seq), st)
        return doc2, st2, changed, json.loads(reply)

    # ------------------------------------------------------------------
    # (a) RED leg: wiring exported, dispatch table NOT reshaped
    # ------------------------------------------------------------------
    def test_red_leg_timeline_wiring_exported():
        _require_wiring()
        js = fx_surface.TIMELINE_WIRING_JS
        assert isinstance(js, str) and js.strip().startswith("(function () {")
        # a distinct client script, not a re-export of the rung012/014 ones
        assert js != fx_surface.BRIDGE_CLIENT_JS
        assert js != fx_surface.STAGE_WIRING_JS

    def test_rung015_adds_no_bridge_commands():
        _require_wiring()
        # wiring, not new bridge commands: the dispatch table is exactly
        # what rung012 shipped (rung014's five included)
        _require_wiring()
        assert set(bridge._HANDLERS) == RUNG012_COMMANDS

    def test_timeline_wiring_is_guarded_and_sends_the_tl_commands():
        _require_wiring()
        js = fx_surface.TIMELINE_WIRING_JS
        # double-install guard (embedded + UserScript-injected)
        assert "window.fxTimelineWired" in js
        # headless guard: no timeline element -> no listeners, no throw
        assert 'getElementById("timeline")' in js
        # guarded on webkit presence: send() requires the rung012 bridge
        assert "window.webkit" in js and "messageHandlers.flashx" in js
        # every rung012 tl_* command the wiring maps is sent by name
        for cmd in (
            "tl_add_layer",
            "tl_delete_layer",
            "tl_rename_layer",
            "tl_set_visible",
            "tl_set_locked",
            "tl_insert_frame",
            "tl_insert_keyframe",
            "tl_insert_blank_keyframe",
            "tl_scrub",
        ):
            assert f'send("{cmd}"' in js

    def test_timeline_wiring_maps_the_documented_affordances():
        _require_wiring()
        js = fx_surface.TIMELINE_WIRING_JS
        # layer ops: eye/lock toggle from the row's data-visible/locked,
        # per-row del gate, add-layer button, inline rename input
        assert 'data-visible") === "off"' in js
        assert 'data-locked") === "off"' in js
        assert 'closest(".layer-del")' in js
        assert 'getElementById("tl-add-layer")' in js
        assert "dblclick" in js and 'closest(".layer-name")' in js
        assert "createElement" in js  # the inline rename input
        # playhead: cell pointerdown + drag; frame cells are the track
        assert "pointerdown" in js and "pointermove" in js
        # frame ops on the playhead layer via F5/F6/F7 (timeline.py's
        # deferred key wiring)
        for key in ("F5", "F6", "F7"):
            assert f'evt.key === "{key}"' in js

    def test_playback_loop_is_client_side_only():
        _require_wiring()
        js = fx_surface.TIMELINE_WIRING_JS
        # the loop lives in the page: a timer sends tl_scrub 1..duration
        assert "setInterval" in js and "clearInterval" in js
        assert 'send("tl_scrub"' in js
        assert 'getElementById("play-doc")' in js
        assert 'getElementById("stop-doc")' in js
        assert 'getElementById("tl-add-layer")' in js
        assert "data-duration" in js
        # ... and the server never learned a playback command
        for banned in ("play_doc", "playback", "tl_play", "tl_stop"):
            assert banned not in bridge._HANDLERS

    # ------------------------------------------------------------------
    # (b) the emitted surface: timeline bar, row attributes, script tag
    # ------------------------------------------------------------------
    def test_surface_embeds_timeline_wiring_after_stage_wiring():
        _require_wiring()
        doc = Document()
        doc.scene.layers.append(_doc_layer())
        out = fx_surface.surface_html(doc)
        assert (
            '<script id="timeline-wiring">' + fx_surface.TIMELINE_WIRING_JS + "</script>"
        ) in out
        assert (
            out.index('<script id="bridge-client">')
            < out.index('<script id="stage-wiring">')
            < out.index('<script id="timeline-wiring">')
        )
        assert fx_surface.surface_html(doc) == out  # deterministic bytes

    def test_surface_emits_the_timeline_bar_and_controls():
        _require_wiring()
        # empty document: no layers -> duration 0 (play is a no-op)
        empty = fx_surface.surface_html(Document())
        assert '<div id="timeline-bar" data-duration="0">' in empty
        assert '<button id="play-doc">play</button>' in empty
        assert '<button id="stop-doc">stop</button>' in empty
        assert '<button id="tl-add-layer">add layer</button>' in empty
        # one layer of frame_count 1 -> duration 1; the row carries its
        # bottom-to-top scene index and a per-row delete gate
        doc = Document()
        doc.scene.layers.append(_doc_layer(frame_count=1))
        one = fx_surface.surface_html(doc)
        assert '<div id="timeline-bar" data-duration="1">' in one
        assert '<div class="layer-row" data-layer="Layer 1" data-layer-index="0">' in one
        assert '<span class="layer-del">del</span>' in one

    def test_row_layer_index_is_the_scene_index_not_the_dom_row():
        _require_wiring()
        # rows render TOP of the stack first (reversed), so the DOM row
        # order is the REVERSE of the scene index the client must send —
        # the emitted data-layer-index pins that mapping.
        doc = Document()
        doc.scene.layers.append(_doc_layer("bottom"))
        doc.scene.layers.append(_doc_layer("top"))
        out = fx_surface.surface_html(doc)
        assert '<div class="layer-row" data-layer="top" data-layer-index="1">' in out
        assert '<div class="layer-row" data-layer="bottom" data-layer-index="0">' in out
        assert out.index('data-layer="top"') < out.index('data-layer="bottom"')

    def test_app_injects_timeline_wiring_alongside_stage_wiring():
        _require_wiring()
        # two-branch gi guard, real assertions in each branch (no skip)
        if fx_app.HAS_GTK_WEBKIT:
            assert callable(fx_app.wire_bridge)
            assert fx_app.TIMELINE_WIRING_JS == fx_surface.TIMELINE_WIRING_JS
        else:
            with pytest.raises(RuntimeError, match="GTK4/WebKit unavailable"):
                fx_app.wire_bridge(
                    object(),
                    {"doc": Document(), "state": bridge.EditState()},
                )
        # either way the injection rides wire_bridge (rung014 pattern)
        source = inspect.getsource(fx_app.wire_bridge)
        assert "TIMELINE_WIRING_JS" in source
        assert fx_app.__all__ == ["HAS_GTK_WEBKIT", "build_window", "wire_bridge", "main"]

    # ------------------------------------------------------------------
    # (c) layer ops through the bridge path (rung007 semantics)
    # ------------------------------------------------------------------
    def test_tl_add_layer_default_names_and_ordering():
        _require_wiring()
        doc = Document()
        doc.scene.layers.append(_doc_layer("Layer 1"))
        doc2, _state, changed, reply = _run(doc, "tl_add_layer", {})
        assert changed is True and reply["changed"] is True
        assert [l.name for l in doc2.scene.layers] == ["Layer 1", "Layer 2"]
        # appended ABOVE the current top of the stack (Flash MX)
        assert doc2.scene.layers[-1].name == "Layer 2"

    def test_tl_add_layer_explicit_name_and_skips_taken_defaults():
        _require_wiring()
        doc = Document()
        doc.scene.layers.append(_doc_layer("Layer 1"))
        doc2, _s, _c, _r = _run(doc, "tl_add_layer", {"name": "Layer 2"})
        doc3, _s2, _c2, _r2 = _run(doc2, "tl_add_layer", {})
        assert [l.name for l in doc3.scene.layers] == ["Layer 1", "Layer 2", "Layer 3"]

    def test_tl_delete_layer_removes_and_refuses_the_last_layer():
        _require_wiring()
        doc = Document()
        doc.scene.layers.append(_doc_layer("Layer 1"))
        doc.scene.layers.append(_doc_layer("extra"))
        doc2, _s, changed, reply = _run(doc, "tl_delete_layer", {"layer": 1})
        assert changed is True
        assert [l.name for l in doc2.scene.layers] == ["Layer 1"]
        # the last remaining layer cannot be deleted (Flash refuses)
        before = canonical_text(doc2)
        _doc3, _s2, changed2, reply2 = _run(doc2, "tl_delete_layer", {"layer": 0})
        assert changed2 is False and reply2["error"]["cmd"] == "tl_delete_layer"
        assert "cannot delete the last layer" in reply2["error"]["message"]
        assert canonical_text(doc2) == before

    def test_tl_rename_layer_changed_iff_the_name_differs():
        _require_wiring()
        doc = Document()
        doc.scene.layers.append(_doc_layer("Layer 1"))
        doc2, _s, changed, reply = _run(doc, "tl_rename_layer", {"layer": 0, "name": "sky"})
        assert changed is True and doc2.scene.layers[0].name == "sky"
        # same-value write is NOT a change (rung012 measured semantics)
        _doc3, _s2, changed2, reply2 = _run(doc2, "tl_rename_layer", {"layer": 0, "name": "sky"})
        assert changed2 is False and "error" not in reply2

    def test_tl_set_visible_and_locked_toggles_change_iff_the_flag_differs():
        _require_wiring()
        doc = Document()
        doc.scene.layers.append(_doc_layer())
        doc2, _s, changed, _r = _run(doc, "tl_set_visible", {"layer": 0, "visible": False})
        assert changed is True and doc2.scene.layers[0].visible is False
        _doc3, _s2, changed2, _r2 = _run(doc2, "tl_set_visible", {"layer": 0, "visible": False})
        assert changed2 is False  # same-value write
        doc4, _s3, changed3, _r3 = _run(doc2, "tl_set_locked", {"layer": 0, "locked": True})
        assert changed3 is True and doc4.scene.layers[0].locked is True
        # lock is an EDIT gate only: the render flag is untouched
        assert doc4.scene.layers[0].visible is False

    def test_layer_op_bad_args_and_out_of_range_are_error_envelopes():
        _require_wiring()
        doc = Document()
        doc.scene.layers.append(_doc_layer())
        before = canonical_text(doc)
        for cmd, args in (
            ("tl_delete_layer", {"layer": 5}),
            ("tl_delete_layer", {"layer": "0"}),
            ("tl_rename_layer", {"layer": 0}),
            ("tl_rename_layer", {"layer": 0, "name": ""}),
            ("tl_set_visible", {"layer": 0, "visible": "no"}),
            ("tl_set_locked", {"layer": 0, "locked": 1}),
        ):
            _doc2, _s, changed, reply = _run(doc, cmd, args)
            assert changed is False and reply["error"]["cmd"] == cmd
        assert canonical_text(doc) == before

    # ------------------------------------------------------------------
    # (d) frame ops through the bridge path (rung007 F5/F6/F7 semantics)
    # ------------------------------------------------------------------
    def test_tl_insert_frame_extends_duration_idempotently():
        _require_wiring()
        doc = Document()
        doc.scene.layers.append(_doc_layer(frame_count=1))
        doc2, _s, changed, _r = _run(doc, "tl_insert_frame", {"layer": 0, "frame": 5})
        assert changed is True and doc2.scene.layers[0].timeline.frame_count == 5
        assert doc2.scene.layers[0].timeline.keyframes == []  # F5 makes no keyframe
        # re-F5 at the same frame: no change (idempotent)
        _doc3, _s2, changed2, reply2 = _run(doc2, "tl_insert_frame", {"layer": 0, "frame": 5})
        assert changed2 is False and "error" not in reply2

    def test_tl_insert_keyframe_copies_previous_content_once():
        _require_wiring()
        doc = Document()
        doc.scene.layers.append(_doc_layer(frame_count=10))
        # F6 at frame 1 (no predecessor -> empty content)
        doc2, _s, changed, _r = _run(doc, "tl_insert_keyframe", {"layer": 0, "frame": 1})
        assert changed is True
        assert [k.index for k in doc2.scene.layers[0].timeline.keyframes] == [0]
        # F5 to extend, then F6 at 5 -> changed, idempotent on re-send
        doc3, _s2, _c, _r2 = _run(doc2, "tl_insert_frame", {"layer": 0, "frame": 10})
        doc4, _s3, changed3, _r3 = _run(doc3, "tl_insert_keyframe", {"layer": 0, "frame": 5})
        assert changed3 is True
        _doc5, _s4, changed4, reply4 = _run(doc4, "tl_insert_keyframe", {"layer": 0, "frame": 5})
        assert changed4 is False and "error" not in reply4

    def test_tl_insert_blank_keyframe_ends_the_carried_content():
        _require_wiring()
        doc = Document()
        doc.scene.layers.append(
            _doc_layer(
                frame_count=10,
                keyframes=[Keyframe(index=0)],
            )
        )
        doc2, _s, changed, _r = _run(
            doc, "tl_insert_blank_keyframe", {"layer": 0, "frame": 5}
        )
        assert changed is True
        kfs = {k.index: k for k in doc2.scene.layers[0].timeline.keyframes}
        assert kfs[4].blank is True and kfs[4].shapes == [] and kfs[4].placements == []
        assert kfs[0].blank is False  # the earlier keyframe is untouched
        _doc3, _s2, changed2, reply2 = _run(
            doc2, "tl_insert_blank_keyframe", {"layer": 0, "frame": 5}
        )
        assert changed2 is False and "error" not in reply2

    def test_tl_keyframe_beyond_duration_is_refused_and_no_mutation():
        _require_wiring()
        doc = Document()
        doc.scene.layers.append(_doc_layer(frame_count=1))
        before = canonical_text(doc)
        _doc2, _s, changed, reply = _run(doc, "tl_insert_keyframe", {"layer": 0, "frame": 10})
        assert changed is False and reply["error"]["cmd"] == "tl_insert_keyframe"
        assert "beyond the timeline duration" in reply["error"]["message"]
        assert canonical_text(doc) == before
        _doc3, _s2, changed2, reply2 = _run(
            doc, "tl_insert_blank_keyframe", {"layer": 0, "frame": 10}
        )
        assert changed2 is False and reply2["error"]["cmd"] == "tl_insert_blank_keyframe"
        assert canonical_text(doc) == before

    def test_tl_insert_frame_bad_args_are_error_envelopes():
        _require_wiring()
        doc = Document()
        doc.scene.layers.append(_doc_layer(frame_count=1))
        before = canonical_text(doc)
        for args in ({"layer": 0, "frame": "5"}, {"layer": 0, "frame": 0}, {"frame": 2}):
            _doc2, _s, changed, reply = _run(doc, "tl_insert_frame", args)
            assert changed is False and reply["error"]["cmd"] == "tl_insert_frame"
        assert canonical_text(doc) == before

    # ------------------------------------------------------------------
    # (e) tl_scrub EXACTLY as rung012 shipped it: a query, never a write
    # ------------------------------------------------------------------
    def test_tl_scrub_is_a_query_with_changed_false_and_no_surface():
        _require_wiring()
        doc = Document()
        doc.scene.layers.append(
            _doc_layer(
                frame_count=5,
                keyframes=[Keyframe(index=0)],
            )
        )
        for frame in (1, 2, 3, 4, 5):
            _doc2, state2, changed, reply = _run(doc, "tl_scrub", {"frame": frame})
            assert changed is False  # rung012 shipped scrub as changed=False
            assert reply["changed"] is False
            assert reply["surface"] is None  # no reload on a query
            assert "error" not in reply
            # the edit state rides through untouched
            assert state2.active_tool == "selection"
            assert state2.selected == []

    def test_tl_scrub_bad_frames_are_error_envelopes():
        _require_wiring()
        doc = Document()
        doc.scene.layers.append(_doc_layer(frame_count=5))
        before = canonical_text(doc)
        for args in ({"frame": 0}, {"frame": -1}, {"frame": "2"}, {}):
            _doc2, _s, changed, reply = _run(doc, "tl_scrub", args)
            assert changed is False and reply["error"]["cmd"] == "tl_scrub"
        assert canonical_text(doc) == before

    def test_full_playback_sweep_never_mutates_the_document():
        _require_wiring()
        # the JS loop sends tl_scrub for frame = 1..doc_duration; a full
        # sweep (plus the loop wrap back to 1) must leave the Document
        # bytes and the edit state unchanged
        doc = Document()
        doc.scene.layers.append(
            _doc_layer(
                frame_count=10,
                keyframes=[Keyframe(index=0), Keyframe(index=8, blank=True)],
            )
        )
        doc.scene.layers.append(
            _doc_layer("fx", frame_count=10, keyframes=[Keyframe(index=2)])
        )
        before = canonical_text(doc)
        state = bridge.EditState()
        state.selected = [(0, 1)]
        state.active_tool = "rectangle"
        duration = max(l.timeline.frame_count for l in doc.scene.layers)
        assert duration == 10
        for sweep in (1, 2):  # two full loops — the looping case
            for frame in range(1, duration + 1):
                doc2, state2, changed, reply = _run(
                    doc, "tl_scrub", {"frame": frame}, state=state
                )
                assert changed is False
                assert reply["changed"] is False and reply["surface"] is None
                assert "error" not in reply
        assert canonical_text(doc) == before
        assert state.selected == [(0, 1)]
        assert state.active_tool == "rectangle"
