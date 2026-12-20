"""rung018 — flashx_author: AI-friendly authoring SDK over flashx_ir.

Gates under test (docs/AUTHOR_SDK_SPEC.md, Tier 1):
  1. naming  — widget() structured args generate the contract name;
               "__"/non-ASCII/alias/action-regex refusals at call time.
  2. page law — k-th distinct first-tab rule + keyframe REPLACE wrapped
               in page-scoped helpers.
  3. mailbox — rect validated against Author(w, h) bounds at call time.
  4. geometry — built-in per-page AABB disjointness (hermetic; the
               FLASHX_SPATIAL_ORACLE hook is optional and tests NEVER
               depend on or skip for an external binary).
  5. caps    — 32 widgets/page, 16 actions total, 8 api: endpoints.
  6. color   — optional additive pass-through, wire format [r, g, b],
               omitted when None (PlacedInstance.name zero-churn idiom).

RED-LEG IDIOM: on the unpatched tree flashx_author and
PlacedInstance.color are both absent; this file must then fail with an
assertion (pytest rc=1), never a collection error (rc=2).
"""

import dataclasses
import importlib.util
import json
import os
from pathlib import Path

import pytest

from flashx_ir.model import PlacedInstance

HAS_SDK = (
    importlib.util.find_spec("flashx_author") is not None
    and "color" in {f.name for f in dataclasses.fields(PlacedInstance)}
)

if not HAS_SDK:

    def test_author_sdk_red_leg():
        assert False, "flashx_author not implemented yet (RED leg)"

else:
    from flashx_author import (
        MAX_ACTIONS,
        MAX_API_ENDPOINTS,
        MAX_WIDGETS_PER_PAGE,
        Author,
        AuthorCapError,
        AuthorError,
        AuthorGeometryError,
        AuthorMailboxError,
        AuthorNamingError,
        AuthorPageError,
        AuthorTargetError,
    )
    from flashx_ir.export_pixel_page import export_pixel_page_spec, write_spec
    from flashx_ir.model import (
        Color,
        Document,
        Keyframe,
        Layer,
        LibrarySymbol,
        PlacedInstance,
        QuadraticEdge,
        Shape,
        Timeline,
    )

    # ------------------------------------------------------------------
    # hand-built doc fixtures (independent of the SDK; golden master)
    # ------------------------------------------------------------------
    def _rect_outline(w, h):
        return [
            QuadraticEdge(control=(0, 0), end=(w, 0)),
            QuadraticEdge(control=(w, 0), end=(w, h)),
            QuadraticEdge(control=(w, h), end=(0, h)),
            QuadraticEdge(control=(0, h), end=(0, 0)),
        ]

    def _translation(x, y):
        from flashx_ir.model import TransformMatrix

        return TransformMatrix(a=1.0, b=0.0, c=0.0, d=1.0, tx=float(x), ty=float(y))

    def _hand_doc():
        """Hand-built equivalent of the SDK legal doc in the golden test."""
        doc = Document(stage_width=255, stage_height=255)
        layer = Layer(name="pages")
        doc.scene.layers.append(layer)
        sym_specs = {
            "hs1": (48, 20),
            "hs2": (40, 16),
            "hs3": (48, 20),
            "hs4": (80, 12),
        }
        for sname, (w, h) in sym_specs.items():
            doc.scene.library[sname] = LibrarySymbol(
                name=sname,
                timeline=Timeline(
                    frame_count=1,
                    keyframes=[
                        Keyframe(
                            index=0,
                            shapes=[Shape(fill=Color(255, 255, 255), outline=_rect_outline(w, h))],
                        )
                    ],
                ),
            )
        kf0 = Keyframe(
            index=0,
            placements=[
                PlacedInstance("hs1", _translation(8, 8), 1, name="tab__STATUS__page_status"),
                PlacedInstance(
                    "hs2", _translation(8, 32), 2, name="btn__OK__api_ping",
                    color=Color(46, 139, 87),
                ),
            ],
        )
        kf1 = Keyframe(
            index=1,
            placements=[
                PlacedInstance("hs3", _translation(8, 8), 1, name="tab__ABOUT__page_about"),
                PlacedInstance("hs4", _translation(60, 32), 2, name="txt__Hello_World__page_about"),
            ],
        )
        layer.timeline = Timeline(frame_count=2, keyframes=[kf0, kf1])
        return doc

    def _sdk_doc():
        a = Author(255, 255)
        p1 = a.page("MAIN")
        p1.widget("tab", text="STATUS", action="page:status", rect=(8, 8, 48, 20))
        p1.widget(
            "button", text="OK", action="api:ping", rect=(8, 32, 40, 16),
            color=(46, 139, 87),
        )
        p2 = a.page("ABOUT")
        p2.widget("tab", text="ABOUT", action="page:about", rect=(8, 8, 48, 20))
        p2.widget("text", text="Hello_World", action="page:about", rect=(60, 32, 80, 12))
        return a

    # ------------------------------------------------------------------
    # gate 1 — naming (unrepresentable at call time)
    # ------------------------------------------------------------------
    def _one_widget(wtype="tab", text="T", action="page:t", rect=(8, 8, 20, 10)):
        a = Author(255, 255)
        p = a.page("P1")
        return a, p, p.widget(wtype, text=text, action=action, rect=rect)

    def test_naming_rejects_double_underscore_in_text():
        with pytest.raises(AuthorNamingError):
            _one_widget(text="STA__TUS")

    def test_naming_rejects_non_ascii_text():
        with pytest.raises(AuthorNamingError):
            _one_widget(text="Stätus")

    def test_naming_rejects_empty_text():
        with pytest.raises(AuthorNamingError):
            _one_widget(text="")

    def test_naming_rejects_double_underscore_in_action():
        with pytest.raises(AuthorNamingError):
            _one_widget(action="page:sta__tus")

    def test_naming_rejects_bad_action_class():
        for bad in ("url:home", "page:", "page:has space", "api:", "status"):
            with pytest.raises(AuthorNamingError):
                _one_widget(action=bad)

    def test_naming_rejects_unknown_type():
        with pytest.raises(AuthorNamingError):
            _one_widget(wtype="slider")

    def test_naming_alias_normalization_distinct_outputs():
        """DISTINCT-INPUT GATE: 5 distinct aliases -> 5 distinct emitted types."""
        a = Author(255, 255)
        p = a.page("P1")
        rects = [(8, 8 + i * 30, 60, 20) for i in range(5)]
        for i, (alias, act) in enumerate([
            ("button", "api:b"),
            ("text", "page:tx"),
            ("header", "page:hd"),
            ("card", "api:c"),
            ("tab", "page:tb"),
        ]):
            p.widget(alias, text="W%d" % i, action=act, rect=rects[i])
        spec = export_pixel_page_spec(a._doc)
        types = [w["type"] for w in spec["pages"][0]["widgets"]]
        assert len(set(types)) == 5, types
        assert set(types) == {"button", "text", "header", "card", "tab"}

    def test_naming_accepts_contract_prefixes_too():
        a, p, w = _one_widget(wtype="btn")
        spec = export_pixel_page_spec(a._doc)
        assert spec["pages"][0]["widgets"][0]["type"] == "button"

    # ------------------------------------------------------------------
    # gate 2 — page law (k-th distinct first-tab; keyframe REPLACE)
    # ------------------------------------------------------------------
    def test_page_law_rejects_duplicate_first_tab_target():
        a = Author(255, 255)
        pa = a.page("A")
        pa.widget("tab", text="A", action="page:alpha", rect=(8, 8, 48, 20))
        pb = a.page("B")
        with pytest.raises(AuthorPageError):
            pb.widget("tab", text="B", action="page:alpha", rect=(8, 8, 48, 20))

    def test_page_law_first_tab_only_first_counts():
        """A non-first tab widget must not hijack the page-name rule."""
        a = Author(255, 255)
        pa = a.page("A")
        pa.widget("tab", text="A", action="page:alpha", rect=(8, 8, 48, 20))
        pb = a.page("B")
        pb.widget("btn", text="X", action="api:x", rect=(8, 8, 48, 20))
        # second tab on page B with a DIFFERENT target: legal (first tab
        # rule only names the page; only the FIRST tab's target counts)
        pb.widget("tab", text="B", action="page:beta", rect=(8, 40, 48, 20))
        spec = export_pixel_page_spec(a._doc)
        assert [p["name"] for p in spec["pages"]] == ["alpha", "beta"]

    def test_page_law_rejects_duplicate_page_labels():
        a = Author(255, 255)
        a.page("SAME")
        with pytest.raises(AuthorPageError):
            a.page("SAME")

    def test_keyframe_replace_pages_are_independent():
        """Page 2 content must REPLACE, not accumulate page 1 content."""
        a = _sdk_doc()
        spec = export_pixel_page_spec(a._doc)
        texts = [[w["text"] for w in p["widgets"]] for p in spec["pages"]]
        assert texts[0] == ["STATUS", "OK"]
        assert texts[1] == ["ABOUT", "Hello_World"]

    # ------------------------------------------------------------------
    # gate 3 — mailbox at author time
    # ------------------------------------------------------------------
    def test_mailbox_rejects_negative_origin():
        with pytest.raises(AuthorMailboxError):
            _one_widget(rect=(-1, 8, 20, 10))

    def test_mailbox_rejects_degenerate_size():
        with pytest.raises(AuthorMailboxError):
            _one_widget(rect=(8, 8, 0, 10))
        with pytest.raises(AuthorMailboxError):
            _one_widget(rect=(8, 8, 20, -3))

    def test_mailbox_rejects_overflow_beyond_255():
        with pytest.raises(AuthorMailboxError):
            _one_widget(rect=(200, 200, 60, 60))

    def test_mailbox_rejects_overflow_beyond_author_bounds():
        a = Author(100, 100)
        p = a.page("P1")
        with pytest.raises(AuthorMailboxError):
            p.widget("tab", text="T", action="page:t", rect=(90, 90, 20, 20))

    def test_mailbox_rejects_bounds_above_255_at_construction():
        with pytest.raises(AuthorMailboxError):
            Author(300, 100)
        with pytest.raises(AuthorMailboxError):
            Author(0, 10)

    # ------------------------------------------------------------------
    # gate 4 — built-in per-page AABB geometry (hermetic, skip-free)
    # ------------------------------------------------------------------
    def test_geometry_builtin_gate_refuses_overlap_same_page():
        """Two-branch guard, oracle-ABSENT branch: built-in gate must
        refuse overlap with no external oracle configured (default env)."""
        assert os.environ.get("FLASHX_SPATIAL_ORACLE") in (None, "")
        a = Author(255, 255)
        p = a.page("P1")
        p.widget("tab", text="A", action="page:a", rect=(8, 8, 60, 40))
        with pytest.raises(AuthorGeometryError):
            p.widget("tab", text="B", action="page:b", rect=(40, 20, 60, 40))

    def test_geometry_touching_edges_are_legal():
        a = Author(255, 255)
        p = a.page("P1")
        p.widget("tab", text="A", action="page:a", rect=(8, 8, 60, 40))
        p.widget("tab", text="B", action="page:b", rect=(68, 8, 60, 40))
        spec = export_pixel_page_spec(a._doc)
        assert len(spec["pages"][0]["widgets"]) == 2

    def test_geometry_per_page_not_global():
        """The global pass false-fails multi-page docs; identical rects on
        DIFFERENT pages must be legal (per-page gate)."""
        a = Author(255, 255)
        p1 = a.page("P1")
        p1.widget("tab", text="A", action="page:a", rect=(8, 8, 60, 40))
        p2 = a.page("P2")
        p2.widget("tab", text="B", action="page:b", rect=(8, 8, 60, 40))
        spec = export_pixel_page_spec(a._doc)
        assert [p["name"] for p in spec["pages"]] == ["a", "b"]

    def test_geometry_oracle_hook_accepted_but_never_required():
        """The pluggable hook is optional plumbing only: an Author built
        without it still enforces the built-in gate (no skip, no external
        binary). This test asserts behavior, never absence-skips."""
        a = Author(255, 255, spatial_oracle=None)
        p = a.page("P1")
        p.widget("tab", text="A", action="page:a", rect=(8, 8, 60, 40))
        with pytest.raises(AuthorGeometryError):
            p.widget("tab", text="B", action="page:b", rect=(8, 8, 60, 40))

    def test_geometry_oracle_hook_callable_invoked_with_rects(tmp_path):
        """A callable hook IS invoked at write_spec time with the page's
        rects — proves the non-None hook path, not just acceptance."""
        calls = []

        def spy_oracle(rects):
            calls.append(list(rects))

        a = Author(255, 255, spatial_oracle=spy_oracle)
        p = a.page("P1")
        p.widget("tab", text="A", action="page:a", rect=(8, 8, 60, 40))
        p.widget("btn", text="B", action="api:ping", rect=(8, 52, 60, 24))
        a.write_spec(tmp_path / "spec.json")
        assert calls == [[(8, 8, 60, 40), (8, 52, 60, 24)]]

        # a REJECTING callable hook must fail write_spec (gate stays loud)
        def rejecting_oracle(rects):
            raise AuthorGeometryError("oracle rejects")

        b = Author(255, 255, spatial_oracle=rejecting_oracle)
        q = b.page("P1")
        q.widget("tab", text="A", action="page:a", rect=(8, 8, 60, 40))
        with pytest.raises(AuthorGeometryError):
            b.write_spec(tmp_path / "spec2.json")

    # ------------------------------------------------------------------
    # gate 5 — tenant caps
    # ------------------------------------------------------------------
    def test_cap_max_widgets_per_page():
        a = Author(255, 255)
        p = a.page("P1")
        for i in range(MAX_WIDGETS_PER_PAGE):
            x = 4 + (i % 8) * 31
            y = 4 + (i // 8) * 31
            p.widget("tab", text="W%d" % i, action="api:ping", rect=(x, y, 24, 24))
        with pytest.raises(AuthorCapError):
            p.widget("tab", text="OVER", action="api:ping", rect=(4, 4 + 4 * 31, 24, 24))

    def test_cap_max_actions_total():
        a = Author(255, 255)
        p = a.page("P1")
        # 8 distinct api endpoints + page targets up to the 16-action cap
        for i in range(8):
            p.widget("tab", text="A%d" % i, action="api:e%d" % i, rect=(4 + i * 12, 4, 10, 10))
        for i in range(8):
            p.widget("tab", text="P%d" % i, action="page:p%d" % i, rect=(4 + i * 12, 20, 10, 10))
        # 17th DISTINCT action refuses (dangling targets are gate-1's
        # write_spec concern; the cap fires first, at call time)
        with pytest.raises(AuthorCapError):
            p.widget("tab", text="X", action="page:overflow", rect=(4, 36, 10, 10))

    def test_cap_max_api_endpoints():
        a = Author(255, 255)
        p = a.page("P1")
        for i in range(MAX_API_ENDPOINTS):
            p.widget("tab", text="A%d" % i, action="api:e%d" % i, rect=(4 + i * 12, 4, 10, 10))
        with pytest.raises(AuthorCapError):
            p.widget("tab", text="X", action="api:e9", rect=(4, 20, 10, 10))

    def test_cap_repeated_action_does_not_consume_budget():
        a = Author(255, 255)
        p = a.page("P1")
        for i in range(MAX_WIDGETS_PER_PAGE):
            x = 4 + (i % 8) * 31
            y = 4 + (i // 8) * 31
            p.widget("tab", text="W%d" % i, action="api:ping", rect=(x, y, 24, 24))
        # 32 widgets, ONE distinct action / ONE endpoint: no cap trip
        assert len(p.widgets) == MAX_WIDGETS_PER_PAGE

    # ------------------------------------------------------------------
    # gate 1 (write_spec leg) — dangling page targets
    # ------------------------------------------------------------------
    def test_write_spec_refuses_dangling_page_target(tmp_path):
        a = Author(255, 255)
        p = a.page("P1")
        p.widget("tab", text="T", action="page:real", rect=(8, 8, 48, 20))
        p.widget("tab", text="X", action="page:missing", rect=(8, 40, 48, 20))
        with pytest.raises(AuthorTargetError):
            a.write_spec(tmp_path / "spec.json")

    def test_write_spec_refuses_empty_document(tmp_path):
        a = Author(255, 255)
        with pytest.raises(AuthorPageError):
            a.write_spec(tmp_path / "spec.json")

    def test_write_spec_accepts_fallback_page_names(tmp_path):
        """An UNNAMED page (no first tab) is reachable as pageN fallback.

        p2 must hold NO tab at all — a tab with action page:page2 would
        become p2.first_tab_target and the test would prove nothing."""
        a = Author(255, 255)
        p1 = a.page("P1")
        p1.widget("tab", text="T", action="page:real", rect=(8, 8, 48, 20))
        p2 = a.page("P2")
        p2.widget("btn", text="G", action="api:ping", rect=(8, 8, 48, 20))
        text = a.write_spec(tmp_path / "spec.json")
        spec = json.loads(text)
        assert [p["name"] for p in spec["pages"]] == ["real", "page2"]

    def test_first_tab_color_failure_leaves_no_residue():
        """A failing gate on a would-be first tab must not claim the
        target (validation-before-mutation): after the AuthorColorError
        the target is unclaimed and a valid retry succeeds."""
        a = Author(255, 255)
        p1 = a.page("P1")
        p1.widget("tab", text="T", action="page:real", rect=(8, 8, 48, 20))
        p2 = a.page("P2")
        with pytest.raises(AuthorError):
            p2.widget("tab", text="X", action="page:other",
                      rect=(8, 8, 48, 20), color=(999, 0, 0))
        assert p2.first_tab_target is None
        assert "other" not in a._tab_targets
        p2.widget("tab", text="X", action="page:other", rect=(8, 8, 48, 20))
        assert p2.first_tab_target == "other"

    # ------------------------------------------------------------------
    # golden master — SDK bytes == hand-built bytes
    # ------------------------------------------------------------------
    def test_golden_master_sdk_matches_hand_built(tmp_path):
        a = _sdk_doc()
        sdk_bytes = a.write_spec(tmp_path / "sdk.json")
        hand_bytes = write_spec(_hand_doc(), tmp_path / "hand.json")
        assert sdk_bytes == hand_bytes
        spec = json.loads(sdk_bytes)
        assert [p["name"] for p in spec["pages"]] == ["status", "about"]
        by_page = {p["name"]: p for p in spec["pages"]}
        assert by_page["status"]["widgets"][1] == {
            "type": "button", "x": 8, "y": 32, "w": 40, "h": 16,
            "text": "OK", "action": "api:ping", "color": [46, 139, 87],
        }
        assert "color" not in by_page["status"]["widgets"][0]
        assert "color" not in by_page["about"]["widgets"][1]

    # ------------------------------------------------------------------
    # gate 6 — color: additive, pinned wire format, zero-churn
    # ------------------------------------------------------------------
    def test_color_wire_format_when_set():
        a = Author(255, 255)
        p = a.page("P1")
        p.widget("tab", text="T", action="page:t", rect=(8, 8, 48, 20), color=(0x2E, 0x8B, 0x57))
        spec = export_pixel_page_spec(a._doc)
        assert spec["pages"][0]["widgets"][0]["color"] == [46, 139, 87]

    def test_color_absent_when_none():
        a, p, w = _one_widget()
        spec = export_pixel_page_spec(a._doc)
        assert all("color" not in wdg for wdg in spec["pages"][0]["widgets"])

    def test_color_rejects_bad_values():
        a = Author(255, 255)
        p = a.page("P1")
        for bad in ((300, 0, 0), (1, 2), ("a", "b", "c"), (1, 2, 3, 4)):
            with pytest.raises(ValueError):
                p.widget("tab", text="T", action="page:t", rect=(8, 8, 48, 20), color=bad)

    def test_color_zero_churn_placed_instance_to_dict():
        """The PlacedInstance.name idiom: absent color adds NO key."""
        plain = PlacedInstance("s", _translation(1, 2), 1)
        d = plain.to_dict()
        assert "color" not in d
        colored = PlacedInstance("s", _translation(1, 2), 1, color=Color(1, 2, 3))
        assert colored.to_dict()["color"] == [1, 2, 3]
        # round-trip both ways
        assert PlacedInstance.from_dict(d).color is None
        back = PlacedInstance.from_dict(colored.to_dict())
        assert (back.color.r, back.color.g, back.color.b) == (1, 2, 3)
