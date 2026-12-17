"""Panel model tests (rung009): Color Mixer, Color Swatches, Properties
commit rules + surface wiring.

Golden rules exercised here:
- mixer defaults are RANGES (asserted by membership — never equality with
  a vendor hex; UI_SPEC §1 rule);
- hex_of formatting is 2 lowercase hex digits per channel;
- swatch grid dimensions are the DOCUMENTED choice (8 cols x 6 rows);
- commit rule matrix: enter commits / focus-out no-op when unchanged /
  focus-out commits after an edit / Esc reverts and never commits;
- surface bytes are deterministic and carry the mixer, the swatch grid
  and the commit-rule data + JS mirror.
"""

import importlib.util
import json
import os
import re
import sys

HAS_PN = importlib.util.find_spec("flashx_shell.panels") is not None

if not HAS_PN:

    def test_panels_red_leg():
        assert False, "flashx_shell.panels not implemented yet (RED leg)"

else:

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
    from flashx_shell.panels import (
        MIXER_DEFAULT_RANGES,
        SWATCH_COLS,
        SWATCH_ROWS,
        SWATCHES,
        PropertiesState,
        apply_swatch,
        commit,
        commit_payload,
        hex_of,
        mixer_state,
        revert,
        set_alpha,
        set_rgb,
        swatch_at,
        _fmt,
        _swatch_hex,
    )
    from flashx_shell.properties import fields_for
    from flashx_shell.surface import surface_html

    _REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _SRC = os.path.join(_REPO_ROOT, "src")
    if _SRC not in sys.path:
        sys.path.insert(0, _SRC)

    # ------------------------------------------------------------------
    # Fixtures
    # ------------------------------------------------------------------
    def _doc():
        return Document()

    def _tri_doc():
        tri = Shape(
            fill=Color(255, 0, 0),
            outline=[
                QuadraticEdge(control=(10.0, 10.0), end=(90.0, 10.0)),
                QuadraticEdge(control=(90.0, 10.0), end=(50.0, 80.0)),
                QuadraticEdge(control=(50.0, 80.0), end=(10.0, 10.0)),
            ],
        )
        sym = LibrarySymbol(
            "tri",
            Timeline(frame_count=1, keyframes=[Keyframe(index=0, shapes=[tri])]),
        )
        doc = Document(
            stage_width=200,
            stage_height=100,
            background_color=Color(0, 0, 0),
            scene=Scene(library={"tri": sym}, layers=[Layer("bottom")]),
        )
        doc.scene.layers[0].place(
            PlacedInstance("tri", TransformMatrix(1, 0, 0, 1, 100, 20), depth=1)
        )
        return doc

    # ------------------------------------------------------------------
    # (a) Color Mixer
    # ------------------------------------------------------------------
    def test_mixer_defaults_are_ranges_not_brand_hex():
        s = mixer_state()
        assert s["mode"] == "Solid"
        assert s["alpha"] == 100
        # membership in the recorded ranges — never an exact vendor hex
        for ch in ("r", "g", "b"):
            lo, hi = MIXER_DEFAULT_RANGES[ch]
            assert lo <= s[ch] <= hi, (ch, s[ch])
        # era-gray/blue family: blue-leaning, not a saturated brand color
        assert s["b"] > s["r"]
        assert s["g"] >= s["r"]
        # and the default hex is NOT pinned to a range endpoint identity
        assert not hasattr(MIXER_DEFAULT_RANGES, "hex")

    def test_hex_of_two_digit_channels_deterministic():
        assert re.fullmatch(r"#[0-9a-f]{6}", hex_of(mixer_state()))
        s = mixer_state()
        s["r"], s["g"], s["b"] = 0, 7, 255
        assert hex_of(s) == "#0007ff"
        assert hex_of(mixer_state()) == hex_of(mixer_state())

    def test_set_rgb_clamps_and_distinct_inputs_give_distinct_outputs():
        base = mixer_state()
        st = set_rgb(dict(base), 300, -5, 0)
        assert (st["r"], st["g"], st["b"]) == (255, 0, 0)
        # DISTINCT-INPUT gate: 3 distinct inputs -> 3 distinct hex outputs
        outs = {hex_of(set_rgb(dict(base), *rgb)) for rgb in ((0, 0, 0), (255, 255, 255), (10, 20, 30))}
        assert len(outs) == 3

    def test_set_alpha_clamps():
        base = mixer_state()
        assert set_alpha(dict(base), 150)["alpha"] == 100
        assert set_alpha(dict(base), -1)["alpha"] == 0
        assert set_alpha(dict(base), 50)["alpha"] == 50

    # ------------------------------------------------------------------
    # (b) Color Swatches
    # ------------------------------------------------------------------
    def test_swatch_grid_dimensions_are_the_documented_choice():
        # dims fixed in this rung and commented in panels.py — a documented
        # choice resolving UI_SPEC §1's count TODO, not a capture claim
        assert (SWATCH_ROWS, SWATCH_COLS) == (6, 8)
        assert len(SWATCHES) == SWATCH_ROWS
        assert all(len(row) == SWATCH_COLS for row in SWATCHES)

    def test_swatch_at_matches_grid_and_validates_bounds():
        assert swatch_at(0, 0) == SWATCHES[0][0]
        assert swatch_at(5, 7) == SWATCHES[5][7]
        assert swatch_at(2, 3) == _swatch_hex(2, 3)
        with pytest.raises(IndexError):
            swatch_at(6, 0)
        with pytest.raises(IndexError):
            swatch_at(0, 8)
        with pytest.raises(IndexError):
            swatch_at(-1, 0)

    def test_swatch_grid_deterministic_distinct_wellformed():
        flat = [h for row in SWATCHES for h in row]
        assert all(re.fullmatch(r"#[0-9a-f]{6}", h) for h in flat)
        # DISTINCT-INPUT gate: every cell is a distinct color
        assert len(set(flat)) == SWATCH_ROWS * SWATCH_COLS
        assert swatch_at(4, 1) == swatch_at(4, 1)

    def test_apply_swatch_targets_active_well():
        s = apply_swatch(mixer_state(), 4, 2, "fill")
        assert s["active_well"] == "fill"
        assert s["r"] == int(swatch_at(4, 2)[1:3], 16)
        assert hex_of(s) == swatch_at(4, 2)
        st = apply_swatch(mixer_state(), 4, 2, "stroke")
        assert st["active_well"] == "stroke"
        assert hex_of(st) == swatch_at(4, 2)
        with pytest.raises(ValueError):
            apply_swatch(mixer_state(), 0, 0, "both")

    # ------------------------------------------------------------------
    # (c) Properties commit rules
    # ------------------------------------------------------------------
    def test_commit_enter_commits_immediately():
        doc = _doc()
        st = PropertiesState(None, doc)
        commit(st, "frame-rate", "24", "enter")
        assert doc.frame_rate == 24
        assert st.events[-1] == ("commit", "frame-rate", 24.0)
        commit(st, "stage-width", "640", "enter")
        assert doc.stage_width == 640
        commit(st, "stage-height", "480", "enter")
        assert doc.stage_height == 480
        commit(st, "background", "#334455", "enter")
        assert doc.background_color == Color(0x33, 0x44, 0x55)
        # Enter commits even when identical to the last committed value
        commit(st, "frame-rate", "24", "enter")
        assert st.events[-1][0] == "commit"

    def test_commit_focus_out_noop_when_unchanged():
        doc = _doc()
        st = PropertiesState(None, doc)
        commit(st, "frame-rate", "12", "focus-out")  # equals committed "12"
        assert doc.frame_rate == 12
        assert st.events[-1] == ("noop", "frame-rate", "12")
        assert all(e[0] != "commit" for e in st.events)

    def test_commit_focus_out_commits_edited_value_then_noops():
        doc = _doc()
        st = PropertiesState(None, doc)
        commit(st, "frame-rate", "24", "focus-out")
        assert doc.frame_rate == 24
        assert st.events[-1][0] == "commit"
        # baseline advanced: the same text now focus-outs as a no-op
        commit(st, "frame-rate", "24", "focus-out")
        assert st.events[-1][0] == "noop"

    def test_esc_reverts_and_never_commits():
        doc = _doc()
        st = PropertiesState(None, doc)
        out = revert(st, "frame-rate")
        assert out is st
        assert st.events[-1][0] == "revert"
        assert st.events[-1][2] == "12"  # carries the committed text
        assert doc.frame_rate == 12
        assert not any(e[0] == "commit" for e in st.events)

    def test_commit_routes_invalid_and_unknown_to_noop():
        doc = _doc()
        st = PropertiesState(None, doc)
        commit(st, "frame-rate", "abc", "enter")
        assert doc.frame_rate == 12
        assert st.events[-1][0] == "noop"
        commit(st, "background", "red", "enter")
        assert doc.background_color == Color(255, 255, 255)
        assert st.events[-1][0] == "noop"
        commit(st, "no-such-field", "1", "enter")
        assert st.events[-1][0] == "noop"

    def test_commit_rejects_non_commit_keys():
        st = PropertiesState(None, _doc())
        with pytest.raises(ValueError):
            commit(st, "frame-rate", "1", "blur")
        with pytest.raises(ValueError):
            commit(st, "frame-rate", "1", "esc")

    def test_distinct_edits_produce_distinct_commit_events():
        doc = _doc()
        st = PropertiesState(None, doc)
        for v in ("640", "480", "640"):
            commit(st, "stage-width", v, "enter")
        vals = [e[2] for e in st.events if e[0] == "commit"]
        assert vals == [640.0, 480.0, 640.0]
        assert len(set(map(str, vals))) >= 2

    def test_commit_payload_matches_field_set():
        doc = _doc()
        data = json.loads(commit_payload(None, doc))
        got = {f["field"]: (f["kind"], f["committed"]) for f in data["fields"]}
        for name, kind, value in fields_for(None, doc):
            k, c = got[name]
            assert k == kind
            expected = "" if value is None else (_fmt(value) if kind == "number" else str(value))
            assert c == expected

    # ------------------------------------------------------------------
    # (d) Surface wiring
    # ------------------------------------------------------------------
    def test_surface_renders_mixer_and_swatch_grid():
        doc = _doc()
        out = surface_html(doc)
        assert '<select class="mixer-mode">' in out
        assert ">Solid</option>" in out
        assert '<span class="well" data-well="fill"></span>' in out
        assert '<span class="well" data-well="stroke"></span>' in out
        for ch in ("r", "g", "b"):
            assert f'data-channel="{ch}"' in out
        assert 'class="mixer-alpha-input"' in out
        mx = mixer_state()
        assert f'data-hex="{hex_of(mx)}"' in out
        assert out.count('class="swatch"') == SWATCH_ROWS * SWATCH_COLS
        assert f'data-row="5" data-col="7" style="background: {swatch_at(5, 7)};"' in out

    def test_surface_props_inputs_editable_with_commit_data_and_js():
        doc = _doc()
        out = surface_html(doc)
        assert "<input readonly" not in out  # rung005 read-only fields gone
        for name, kind, value in fields_for(None, doc):
            assert f'data-field="{name}" data-kind="{kind}"' in out
        m = re.search(
            r'<script id="commit-data" type="application/json">(.*?)</script>',
            out,
            re.S,
        )
        assert m, "commit-data JSON layer missing"
        data = json.loads(m.group(1))
        assert {f["field"] for f in data["fields"]} == {
            name for name, _, _ in fields_for(None, doc)
        }
        # the JS mirror of the commit semantics is emitted as page-script data
        assert "function fxCommit(" in out
        assert "function fxRevert(" in out
        assert 'key === "focus-out"' in out

    def test_surface_bytes_deterministic_and_doc_distinct():
        a = surface_html(_doc())
        b = surface_html(_doc())
        assert a == b and a.endswith("\n")
        assert a != surface_html(_tri_doc())
