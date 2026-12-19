"""rung016 — live panel commit wiring + Save/Open/Export-SVG actions.

Headless dispatch tests through the rung012 bridge (no gi, no GTK):

- EditState gains the defaulted active_well field; well_select round-trips
  it and swatch_pick applies to the ACTIVE well (rung009 well rules).
- The rung009 commit-rule matrix re-asserted through dispatch: Enter
  commits immediately, focus-out commits only on edit, Esc NEVER commits.
- prop_commit(field="name") routes to the selected PlacedInstance
  (rung013 naming-contract carrier) through panels.commit — public IR
  attributes only, no parallel model.
- fields_for(PlacedInstance, doc) gains the name field; the emitted
  Properties region switches to the selection's field set when the
  selection is non-empty (ticket amendment items #5/#6).
- STAGE_WIRING_JS attaches tool-button click listeners emitting
  tool_select (amendment #4: switching off selection is possible from
  the live UI).
- export_svg handler writes the same bytes as flashx_ir.export_svg
  directly (rung002 byte-determinism law); Save->Load byte round-trip
  through the bridge (rung010 law).

RED-first: on the unpatched tree the new commands (well_select,
export_svg) are unknown and the new fields/scripts are absent — every
leg fires as an ASSERTION failure (rc=1), never a collection error.
"""

import json
import os

import pytest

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
from flashx_ir.export_svg import export_svg
from flashx_ir.persistence import canonical_text
from flashx_shell import bridge, panels
from flashx_shell.properties import fields_for
from flashx_shell.surface import STAGE_WIRING_JS, surface_html


# ----------------------------------------------------------------------
# Fixture (same shape grammar as test_bridge.py): two layers; l0 carries
# two overlapping 100x100 squares (depth 1 at x=0, depth 2 at x=50).
# ----------------------------------------------------------------------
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


def _run(doc, cmd, args=None, state=None, seq=1):
    """dispatch one Command; returns (doc', state', changed, reply-dict).

    The reply is decoded here so a reply that is not valid JSON text
    (e.g. a state object leaking into the envelope) fails LOUDLY —
    the regression guard for the EditState-not-JSON-serializable bug.
    """
    state = state if state is not None else bridge.EditState()
    doc2, state2, changed, reply = bridge.dispatch(
        doc, bridge.Command(cmd, args or {}, seq), state
    )
    assert isinstance(reply, str), f"reply must be a JSON string, got {type(reply)}"
    return doc2, state2, changed, json.loads(reply)


# ----------------------------------------------------------------------
# EditState.active_well + well_select
# ----------------------------------------------------------------------
class TestWellSelect:
    def test_editstate_has_defaulted_active_well(self):
        st = bridge.EditState()
        assert st.active_well == "fill"
        st2 = bridge.EditState()
        st2.active_well = "stroke"
        # distinct inputs -> distinct state
        assert st2.active_well != st.active_well

    def test_well_select_round_trip(self):
        doc = _fixture_doc()
        doc2, state2, changed, reply = _run(doc, "well_select", {"well": "stroke"})
        assert changed is True and reply["changed"] is True
        assert state2.active_well == "stroke"
        assert state2.mixer["active_well"] == "stroke"
        assert canonical_text(doc2) == canonical_text(doc)  # well is edit state
        # selecting the SAME well is not a change
        doc3, state3, changed3, _ = _run(doc2, "well_select", {"well": "stroke"}, state=state2)
        assert changed3 is False
        # back to fill
        doc4, state4, changed4, _ = _run(doc3, "well_select", {"well": "fill"}, state=state3)
        assert changed4 is True and state4.active_well == "fill"

    def test_well_select_rejects_unknown_well_without_mutation(self):
        doc = _fixture_doc()
        state = bridge.EditState()
        doc2, state2, changed, reply = _run(doc, "well_select", {"well": "both"}, state=state)
        assert changed is False
        assert reply["error"]["cmd"] == "well_select"
        assert state2.active_well == "fill"
        assert canonical_text(doc2) == canonical_text(doc)


# ----------------------------------------------------------------------
# swatch_pick applies to the EditState active well
# ----------------------------------------------------------------------
class TestSwatchActiveWell:
    def test_swatch_pick_without_explicit_well_targets_active_well(self):
        doc = _fixture_doc()
        state = bridge.EditState()
        _doc2, state2, _c, _r = _run(doc, "well_select", {"well": "stroke"}, state=state)
        expected = panels.swatch_at(2, 3)
        _doc3, state3, changed3, reply3 = _run(
            doc, "swatch_pick", {"row": 2, "col": 3}, state=state2
        )
        assert changed3 is True and "error" not in reply3
        assert state3.mixer["active_well"] == "stroke"
        hexv = "#{:02x}{:02x}{:02x}".format(
            state3.mixer["r"], state3.mixer["g"], state3.mixer["b"]
        )
        assert hexv == expected
        # an explicit well still wins over the edit-state default
        _doc4, state4, _c4, _r4 = _run(
            doc, "swatch_pick", {"row": 0, "col": 0, "well": "fill"}, state=state3
        )
        assert state4.mixer["active_well"] == "fill"

    def test_swatch_pick_on_unpatched_default_is_fill(self):
        doc = _fixture_doc()
        state = bridge.EditState()
        _doc2, state2, _c, _r = _run(doc, "swatch_pick", {"row": 0, "col": 0}, state=state)
        assert state2.mixer["active_well"] == "fill"
        assert state2.active_well == "fill"


# ----------------------------------------------------------------------
# Commit-rule matrix through the bridge (rung009, re-asserted)
# ----------------------------------------------------------------------
class TestCommitRuleMatrix:
    def test_enter_commits_immediately(self):
        doc = _fixture_doc()
        doc2, _s2, changed, reply = _run(
            doc, "prop_commit", {"field": "background", "value": "#112233", "key": "enter"}
        )
        assert changed is True and reply["changed"] is True
        assert doc2.background_color == Color(0x11, 0x22, 0x33)

    def test_focus_out_without_edit_is_noop(self):
        doc = _fixture_doc()
        doc2, _s2, changed, _r = _run(
            doc, "prop_commit", {"field": "background", "value": "#000000", "key": "focus-out"}
        )
        assert changed is False
        assert doc2.background_color == Color(0, 0, 0)

    def test_focus_out_after_edit_commits(self):
        doc = _fixture_doc()
        doc2, _s2, changed, _r = _run(
            doc, "prop_commit", {"field": "background", "value": "#445566", "key": "focus-out"}
        )
        assert changed is True
        assert doc2.background_color == Color(0x44, 0x55, 0x66)

    def test_escape_never_commits(self):
        doc = _fixture_doc()
        doc2, _s2, changed, reply = _run(
            doc, "prop_commit", {"field": "background", "value": "#abcdef", "key": "escape"}
        )
        assert changed is False
        assert reply["error"]["cmd"] == "prop_commit"
        assert doc2.background_color == Color(0, 0, 0)

    def test_reply_is_json_string_with_doc_envelope(self):
        # regression guard: the reply envelope must serialize cleanly —
        # the EditState object must never leak into the JSON encoder.
        doc = _fixture_doc()
        _doc2, _s2, _c, reply = _run(
            doc, "prop_commit", {"field": "background", "value": "#112233", "key": "enter"}
        )
        assert "state" in reply and "seq" in reply


# ----------------------------------------------------------------------
# prop_commit("name") -> selected PlacedInstance (rung013 carrier)
# ----------------------------------------------------------------------
class TestNameCommit:
    def test_prop_commit_name_routes_to_selected_instance(self):
        doc = _fixture_doc()
        state = bridge.EditState()
        state.selected = [(0, 1)]
        doc2, _s2, changed, reply = _run(
            doc,
            "prop_commit",
            {"field": "name", "value": "btn__TEXT__pulse", "key": "enter"},
            state=state,
        )
        assert changed is True and "error" not in reply
        inst = doc2.scene.layers[0].slots[1]
        assert inst.name == "btn__TEXT__pulse"

    def test_distinct_names_route_distinctly(self):
        doc = _fixture_doc()
        state = bridge.EditState()
        state.selected = [(0, 2)]
        doc2, _s2, _c1, _r1 = _run(
            doc, "prop_commit", {"field": "name", "value": "a__TEXT__x", "key": "enter"},
            state=state,
        )
        doc3, _s3, _c2, _r2 = _run(
            doc2, "prop_commit", {"field": "name", "value": "b__TEXT__y", "key": "enter"},
            state=_s2,
        )
        assert doc3.scene.layers[0].slots[2].name == "b__TEXT__y"
        assert doc3.scene.layers[0].slots[2].name != "a__TEXT__x"

    def test_name_commit_requires_selection(self):
        doc = _fixture_doc()
        _doc2, _s2, changed, reply = _run(
            doc, "prop_commit", {"field": "name", "value": "x__TEXT__y", "key": "enter"}
        )
        # no selection -> document-level field set -> unknown field noop
        assert changed is False


# ----------------------------------------------------------------------
# fields_for(PlacedInstance) gains the name field; props region switches
# ----------------------------------------------------------------------
class TestFieldsForName:
    def test_placed_instance_field_set_leads_with_name(self):
        doc = _fixture_doc()
        inst = doc.scene.layers[0].slots[1]
        fields = fields_for(inst, doc)
        names = [f[0] for f in fields]
        assert names[0] == "name"
        assert "x" in names and "y" in names and "width" in names and "height" in names
        assert fields[0] == ("name", "text", "")  # unnamed instance

    def test_named_instance_reports_its_name(self):
        doc = _fixture_doc()
        inst = doc.scene.layers[0].slots[1]
        inst.name = "btn__TEXT__pulse"
        fields = fields_for(inst, doc)
        assert fields[0] == ("name", "text", "btn__TEXT__pulse")

    def test_commit_payload_includes_name_field(self):
        doc = _fixture_doc()
        inst = doc.scene.layers[0].slots[1]
        payload = json.loads(panels.commit_payload(inst, doc))
        kinds = {f["field"]: f["kind"] for f in payload["fields"]}
        assert kinds["name"] == "text"

    def test_surface_props_switch_to_selection_field_set(self):
        doc = _fixture_doc()
        out0 = surface_html(doc)
        # BEFORE: doc-level field set (non-zero baseline activity)
        assert 'data-field="stage-width"' in out0
        assert 'data-field="name"' not in out0
        # select an instance through the bridge, then re-render
        doc2, state2, changed, _r = _run(doc, "select_click", {"x": 25, "y": 25})
        assert changed is True and state2.selected
        out1 = surface_html(doc2, **bridge.surface_args(doc2, state2))
        assert 'data-field="name"' in out1
        assert 'data-field="stage-width"' not in out1
        assert 'data-kind="text"' in out1
        assert '"commit-data"' in out1


# ----------------------------------------------------------------------
# Tool button wiring (amendment #4)
# ----------------------------------------------------------------------
class TestToolButtonWiring:
    def test_stage_wiring_attaches_tool_button_listeners(self):
        assert 'querySelectorAll("#tools button.tool")' in STAGE_WIRING_JS
        assert 'send("tool_select"' in STAGE_WIRING_JS
        assert 'data-tool' in STAGE_WIRING_JS

    def test_tool_select_still_routes_through_dispatch(self):
        doc = _fixture_doc()
        doc2, state2, changed, _r = _run(doc, "tool_select", {"name": "rectangle"})
        assert changed is True and state2.active_tool == "rectangle"
        doc3, _s3, changed3, reply3 = _run(doc, "tool_select", {"name": "nope"})
        assert changed3 is False and reply3["error"]["cmd"] == "tool_select"


# ----------------------------------------------------------------------
# Panel wiring script + file actions
# ----------------------------------------------------------------------
class TestPanelWiringSurface:
    def test_surface_embeds_panel_wiring_script(self):
        out = surface_html(_fixture_doc())
        assert '<script id="panel-wiring">' in out
        assert "fxPanelWired" in out
        # every panel commit emits through the rung012 bridge commands
        for cmd in (
            "mixer_set_rgb",
            "mixer_set_alpha",
            "swatch_pick",
            "well_select",
            "prop_commit",
            "doc_save",
            "doc_load",
            "export_svg",
        ):
            assert 'send("' + cmd + '"' in out, f"panel wiring missing {cmd}"

    def test_surface_has_save_open_export_actions(self):
        out = surface_html(_fixture_doc())
        assert 'id="doc-save"' in out
        assert 'id="doc-load"' in out
        assert 'id="svg-export"' in out


# ----------------------------------------------------------------------
# export_svg handler + Save/Load round trip
# ----------------------------------------------------------------------
class TestFileActions:
    def test_export_svg_handler_writes_same_bytes_as_direct_export(self, tmp_path):
        doc = _fixture_doc()
        p = tmp_path / "out.svg"
        doc2, _s2, changed, reply = _run(
            doc, "export_svg", {"path": str(p)}
        )
        assert changed is False and "error" not in reply
        assert p.read_bytes() == export_svg(doc).encode("utf-8")
        assert canonical_text(doc2) == canonical_text(doc)  # persistence never mutates

    def test_export_svg_requires_path(self, tmp_path):
        doc = _fixture_doc()
        _doc2, _s2, changed, reply = _run(doc, "export_svg", {})
        assert changed is False
        assert reply["error"]["cmd"] == "export_svg"

    def test_save_load_byte_round_trip_through_bridge(self, tmp_path):
        doc = _fixture_doc()
        p = tmp_path / "doc.flashx.json"
        _doc2, _s2, changed_save, reply_save = _run(doc, "doc_save", {"path": str(p)})
        assert changed_save is False and "error" not in reply_save
        assert p.exists()
        doc3, _s3, changed_load, reply_load = _run(doc, "doc_load", {"path": str(p)})
        assert "error" not in reply_load
        assert canonical_text(doc3) == canonical_text(doc)

    def test_doc_load_missing_file_is_error(self, tmp_path):
        doc = _fixture_doc()
        _doc2, _s2, changed, reply = _run(
            doc, "doc_load", {"path": str(tmp_path / "missing.json")}
        )
        assert changed is False
        assert reply["error"]["cmd"] == "doc_load"
