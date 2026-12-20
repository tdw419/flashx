"""rung019 — Arc 2 dogfood: zone_manager-style fixture rebuilt through
flashx_author (Tier 1 acceptance proof; spec: docs/AUTHOR_SDK_SPEC.md).

The document below is built ENTIRELY through the SDK — no hand-built IR
anywhere. Deliberate law exercises:

- 3 pages (STATUS / ZONES / LOG), each declared with its OWN active tab
  FIRST. The export names each page by its first tab in DEPTH order, not
  x order: every page's depth-1 tab is its own active tab, and the
  sibling nav tabs come after in depth while sitting further LEFT in x.
  Declaring the sibling (page:-targeting) tab first is refused at call
  time with AuthorPageError (k-th DISTINCT first-tab law).
- Every widget carries the optional color field (pinned wire format
  {"color": [r, g, b]}, ints 0-255) — first end-to-end exercise of the
  color path through author() -> PlacedInstance.color -> emitter.
- Nav tab bars share page: targets across pages; the k-th DISTINCT
  first-tab law names the pages status/zones/log.
- write_spec() runs ALL author-time gates, then emits through the
  pinned deterministic emitter; the captured bytes are committed as the
  Tier 1 acceptance artifact (tests/_fixtures/rung019_zone_manager_
  golden.json) and the test regenerates them deterministically.
- compile_rts() smoke as a guarded TWO-BRANCH test with real assertions
  in both branches (toolchain present -> compile succeeds, PNG is
  non-trivial; absent -> the spec bytes are asserted deterministically).
  No skip anywhere.

Clean-room: geometry comes from the mailbox law and the SDK's legality
gates only — never from reference bytes or captures.
"""

import importlib.util
import json
import os

import pytest

_HAS_SDK = importlib.util.find_spec("flashx_author") is not None

_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
FIXTURES_DIR = os.path.join(_TESTS_DIR, "_fixtures")
GOLDEN_PATH = os.path.join(FIXTURES_DIR, "rung019_zone_manager_golden.json")

if not _HAS_SDK:

    def test_author_sdk_red_leg():
        assert False, "flashx_author not importable (RED leg; rung018 SDK absent)"

else:

    from flashx_author import (
        Author,
        AuthorPageError,
        MAX_ACTIONS,
        MAX_API_ENDPOINTS,
        MAX_WIDGETS_PER_PAGE,
    )
    from flashx_ir.export_pixel_page import (
        _DEFAULT_GLYPH_REPO,
        ToolchainError,
        compile_rts,
        export_pixel_page_spec,
    )

    # ------------------------------------------------------------------
    # dogfood palette — every widget is colored via the optional color
    # field (7 distinct colors across 3 roles x pages; distinct-input
    # gate: >= 3 distinct outputs for distinct color inputs)
    # ------------------------------------------------------------------
    C_ACTIVE_TAB = (46, 139, 87)
    C_SIBLING_TAB = (105, 105, 105)
    C_HEADER = (25, 42, 86)
    C_CARD_A = (60, 60, 60)
    C_CARD_B = (80, 80, 80)
    C_BUTTON = (178, 34, 34)
    C_TEXT = (220, 220, 220)
    EXPECTED_COLORS = {
        C_ACTIVE_TAB,
        C_SIBLING_TAB,
        C_HEADER,
        C_CARD_A,
        C_CARD_B,
        C_BUTTON,
        C_TEXT,
    }

    EXPECTED_PAGE_NAMES = ["status", "zones", "log"]
    EXPECTED_ACTIONS = [
        "page:status",
        "page:zones",
        "page:log",
        "api:status.refresh",
        "api:zones.scan",
        "api:log.export",
    ]
    EXPECTED_WIDGETS_TOTAL = 24  # 3 pages x 8 widgets

    # ------------------------------------------------------------------
    # the zone_manager-style document, authored ONLY via the SDK
    # ------------------------------------------------------------------
    def _fill_page(page, label, own_target, other_targets, api_action):
        # Nav bar (y=8, h=14): the page's OWN active tab is declared
        # FIRST (depth 1) even though it sits furthest RIGHT in x; the
        # sibling nav tabs come after in depth while sitting further
        # LEFT in x — naming follows DEPTH order, not x order.
        x_by_target = {own_target: 60, other_targets[0]: 34, other_targets[1]: 8}
        page.widget(
            "tab", label, "page:" + own_target,
            rect=(x_by_target[own_target], 8, 24, 14), color=C_ACTIVE_TAB,
        )
        for target in other_targets:
            page.widget(
                "tab", target.upper(), "page:" + target,
                rect=(x_by_target[target], 8, 24, 14), color=C_SIBLING_TAB,
            )
        page.widget(
            "header", label + " OVERVIEW", "page:" + own_target,
            rect=(8, 26, 110, 12), color=C_HEADER,
        )
        page.widget(
            "card", "PANEL A", "page:" + own_target,
            rect=(8, 42, 60, 80), color=C_CARD_A,
        )
        page.widget(
            "card", "PANEL B", "page:" + own_target,
            rect=(72, 42, 60, 80), color=C_CARD_B,
        )
        page.widget(
            "button", label + " ACTION", api_action,
            rect=(8, 130, 50, 16), color=C_BUTTON,
        )
        page.widget(
            "text", label + " NOTE", "page:" + own_target,
            rect=(8, 150, 110, 12), color=C_TEXT,
        )

    def build_zone_manager():
        """Build the whole 3-page document through the SDK only."""
        a = Author(255, 255)
        layout = [
            ("STATUS", "status", ("zones", "log"), "api:status.refresh"),
            ("ZONES", "zones", ("status", "log"), "api:zones.scan"),
            ("LOG", "log", ("status", "zones"), "api:log.export"),
        ]
        for label, own, others, api in layout:
            _fill_page(a.page(label), label, own, others, api)
        return a

    def _dogfood_spec_dict():
        return export_pixel_page_spec(build_zone_manager().build_doc())

    # ------------------------------------------------------------------
    # page law: wrong tab order is refused AT CALL TIME
    # ------------------------------------------------------------------
    def test_wrong_tab_order_refused_at_call_time():
        # two-state gate (activity BEFORE the refusal): the correct
        # order builds and the page claims its own first-tab target
        a_ok = Author(255, 255)
        _fill_page(
            a_ok.page("STATUS"), "STATUS", "status",
            ("zones", "log"), "api:status.refresh",
        )
        p_ok = a_ok.page("ZONES")
        p_ok.widget(
            "tab", "ZONES", "page:zones",
            rect=(34, 8, 24, 14), color=C_ACTIVE_TAB,
        )
        assert p_ok.first_tab_target == "zones"

        # the wrong-order document: on page ZONES a SIBLING nav tab
        # targeting page:status is declared before the active tab, so
        # it steals first-tab depth 1 — target "status" is already
        # claimed by page STATUS -> AuthorPageError at the call
        a_bad = Author(255, 255)
        _fill_page(
            a_bad.page("STATUS"), "STATUS", "status",
            ("zones", "log"), "api:status.refresh",
        )
        assert a_bad.pages[0].first_tab_target == "status"
        p_bad = a_bad.page("ZONES")
        with pytest.raises(AuthorPageError):
            p_bad.widget(
                "tab", "STATUS", "page:status",
                rect=(8, 8, 24, 14), color=C_SIBLING_TAB,
            )

    # ------------------------------------------------------------------
    # depth order, not x order: the export names each page by its
    # FIRST tab in depth order
    # ------------------------------------------------------------------
    def test_pages_named_by_depth_order_not_x():
        spec = _dogfood_spec_dict()
        assert [pg["name"] for pg in spec["pages"]] == EXPECTED_PAGE_NAMES
        for pg in spec["pages"]:
            tabs = [w for w in pg["widgets"] if w["type"] == "tab"]
            assert len(tabs) == 3
            # widgets emit in depth order, so tabs[0] is the depth-1 tab
            first_by_depth = tabs[0]
            leftmost_by_x = min(tabs, key=lambda w: w["x"])
            # deliberate: the depth-first tab sits further RIGHT than
            # the x-leftmost sibling — x-order naming would name this
            # page after the leftmost sibling's target instead
            assert first_by_depth["x"] > leftmost_by_x["x"]
            assert first_by_depth["action"] == "page:" + pg["name"]

    # ------------------------------------------------------------------
    # color path end to end: every widget colored, pinned wire format
    # ------------------------------------------------------------------
    def test_every_widget_colored_wire_format():
        spec = _dogfood_spec_dict()
        seen_colors = set()
        total = 0
        for pg in spec["pages"]:
            for w in pg["widgets"]:
                total += 1
                assert "color" in w, (
                    f"uncolored widget {w!r} on page {pg['name']!r}"
                )
                c = w["color"]
                assert isinstance(c, list) and len(c) == 3, (
                    f"pinned wire format is [r, g, b], got {c!r}"
                )
                for ch in c:
                    assert isinstance(ch, int) and not isinstance(ch, bool)
                    assert 0 <= ch <= 255
                seen_colors.add(tuple(c))
                # Shape.fill is deliberately NOT emitted (byte-parity law)
                assert "fill" not in w
        assert total == EXPECTED_WIDGETS_TOTAL
        # distinct-input gate: distinct color inputs -> distinct outputs
        assert len(seen_colors) >= 3
        assert seen_colors == EXPECTED_COLORS

    # ------------------------------------------------------------------
    # nav tab bars share page: targets across pages; k-th DISTINCT
    # first-tab law exercised deliberately
    # ------------------------------------------------------------------
    def test_nav_bars_share_page_targets_kth_distinct():
        spec = _dogfood_spec_dict()
        first_targets = []
        for pg in spec["pages"]:
            first_tab = next(
                w for w in pg["widgets"]
                if w["type"] == "tab" and w["action"].startswith("page:")
            )
            first_targets.append(first_tab["action"][len("page:"):])
        # k-th DISTINCT: three pages, three distinct first-tab targets
        assert len(first_targets) == 3
        assert len(set(first_targets)) == 3
        assert set(first_targets) == set(EXPECTED_PAGE_NAMES)
        # each nav bar reaches every page (shared targets)
        for pg in spec["pages"]:
            targets = {
                w["action"] for w in pg["widgets"]
                if w["action"].startswith("page:")
            }
            for name in EXPECTED_PAGE_NAMES:
                assert "page:" + name in targets, (
                    f"page {pg['name']!r} nav bar misses page:{name}"
                )

    # ------------------------------------------------------------------
    # caps/dedup hold under the dogfood document's size
    # ------------------------------------------------------------------
    def test_caps_hold_under_dogfood_size():
        spec = _dogfood_spec_dict()
        assert len(spec["pages"]) == 3
        a = build_zone_manager()
        for p in a.pages:
            assert 0 < len(p.widgets) <= MAX_WIDGETS_PER_PAGE
        assert len(spec["actions"]) == len(EXPECTED_ACTIONS) <= MAX_ACTIONS
        # repeated actions dedup (shared nav targets appear on all 3 pages
        # but count once); api endpoints under cap
        assert set(spec["actions"]) == set(EXPECTED_ACTIONS)
        api_actions = [x for x in spec["actions"] if x.startswith("api:")]
        assert len(api_actions) == 3 <= MAX_API_ENDPOINTS

    # ------------------------------------------------------------------
    # write_spec green through ALL gates + golden acceptance bytes
    # ------------------------------------------------------------------
    def test_write_spec_golden_bytes(tmp_path):
        out = tmp_path / "zone_manager.json"
        text = build_zone_manager().write_spec(out)
        assert out.exists()
        spec = json.loads(text)
        assert [pg["name"] for pg in spec["pages"]] == EXPECTED_PAGE_NAMES
        assert set(spec["actions"]) == set(EXPECTED_ACTIONS)
        # deterministic regeneration: a fresh author produces identical bytes
        again = tmp_path / "again.json"
        assert build_zone_manager().write_spec(again) == text
        # Tier 1 acceptance artifact: the captured spec bytes are committed
        if os.path.exists(GOLDEN_PATH):
            with open(GOLDEN_PATH, encoding="utf-8") as f:
                golden = f.read()
            assert text == golden, "regenerated spec diverged from the golden"
        else:
            assert False, (
                "Tier 1 acceptance artifact missing: "
                "tests/_fixtures/rung019_zone_manager_golden.json is not "
                "committed (RED leg)"
            )

    # ------------------------------------------------------------------
    # compile_rts smoke: guarded two-branch, real assertions in BOTH,
    # no skips
    # ------------------------------------------------------------------
    def test_compile_rts_smoke_two_branch(tmp_path):
        spec_path = tmp_path / "zone_manager.json"
        build_zone_manager().write_spec(spec_path)
        out = tmp_path / "zone_manager.rts.png"

        toolchain_repo = os.environ.get(
            "FLASHX_GLYPH_REPO", str(_DEFAULT_GLYPH_REPO)
        )
        required = [
            os.path.join(toolchain_repo, "programs", "pixel_page_compile.py"),
            os.path.join(toolchain_repo, "programs", "pixel_page.glyph"),
            os.path.join(
                toolchain_repo, "systems", "infinite_map_rs", "target",
                "release", "glyph_assemble_words",
            ),
        ]
        if all(os.path.exists(p) for p in required):
            # toolchain present: the compile must succeed and the PNG
            # must be non-trivial
            result = compile_rts(spec_path, out)
            assert result == str(out)
            assert os.path.exists(out)
            assert out.stat().st_size > 1024
            with open(out, "rb") as f:
                assert f.read(8) == b"\x89PNG\r\n\x1a\n"
        else:
            # toolchain absent: assert the spec bytes deterministically
            assert not os.path.exists(out)
            text = spec_path.read_text(encoding="utf-8")
            spec = json.loads(text)
            assert [pg["name"] for pg in spec["pages"]] == EXPECTED_PAGE_NAMES
            assert spec["actions"] == EXPECTED_ACTIONS
            assert (
                sum(len(pg["widgets"]) for pg in spec["pages"])
                == EXPECTED_WIDGETS_TOTAL
            )
            # determinism: regeneration is byte-identical
            again = tmp_path / "again.json"
            assert build_zone_manager().write_spec(again) == text
            # and compile_rts itself fails closed (never a silent pass)
            with pytest.raises(ToolchainError):
                compile_rts(spec_path, tmp_path / "never.png")
