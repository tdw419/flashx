"""rung020 — Tier 2 sugar over widget(): nav_bar fixed-slot helper,
static-widget default action, flow layout helpers (row / column /
footer band). Spec: docs/AUTHOR_SDK_SPEC.md.

Every helper builds ON TOP of widget(): all six rung018 gates (naming,
page law, mailbox, geometry, caps, color) apply unchanged — the sugar
must be behavior-neutral wherever the explicit path was already legal,
and the per-page disjointness gate stays the referee.

RED-LEG IDIOM (lane rule [10]): on the unpatched tree the rung020
helpers are absent; this file must fail with an assertion (pytest
rc=1), never a collection error (rc=2). The repro branches on the
presence of the helpers and runs real tests when present.
"""

import importlib.util
import json
import os

import pytest

_HAS_SDK = importlib.util.find_spec("flashx_author") is not None

if not _HAS_SDK:

    def test_rung020_red_leg():
        assert False, "flashx_author not importable (RED leg)"

else:
    import flashx_author
    from flashx_author import (
        Author,
        AuthorError,
        AuthorGeometryError,
        AuthorMailboxError,
        AuthorNamingError,
        AuthorPageError,
        Page,
    )
    from flashx_ir.export_pixel_page import export_pixel_page_spec

    _TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
    GOLDEN_PATH = os.path.join(
        _TESTS_DIR, "_fixtures", "rung019_zone_manager_golden.json"
    )

    _HAS_RUNG020 = (
        hasattr(Page, "nav_bar")
        and hasattr(Page, "footer_band")
        and hasattr(flashx_author, "row")
        and hasattr(flashx_author, "column")
    )

    if not _HAS_RUNG020:

        def test_rung020_red_leg():
            assert False, (
                "rung020 Tier 2 helpers (Page.nav_bar / Page.footer_band / "
                "row / column) absent from flashx_author (RED leg)"
            )

    else:

        from flashx_author import column, row

        TABS = ["STATUS", "ZONES", "LOG"]

        # dogfood palette (rung019)
        C_ACTIVE_TAB = (46, 139, 87)
        C_SIBLING_TAB = (105, 105, 105)
        C_HEADER = (25, 42, 86)
        C_CARD_A = (60, 60, 60)
        C_CARD_B = (80, 80, 80)
        C_BUTTON = (178, 34, 34)
        C_TEXT = (220, 220, 220)

        # ------------------------------------------------------------------
        # 1. nav_bar: active-first depth order + fixed slots across pages
        # ------------------------------------------------------------------
        def test_nav_bar_active_first_fixed_slots():
            a = Author(255, 255)
            for label in TABS:
                placed = a.page(label).nav_bar(TABS, label)
                # two-state gate: the helper really placed widgets
                assert len(placed) == 3
                assert a.pages[-1].first_tab_target == label.lower()
            # active tab is emitted FIRST in depth order on every page
            for page in a.pages:
                first = page.widgets[0]
                assert first.prefix == "tab"
                assert first.text == page.name
                assert first.action == "page:" + page.name.lower()
                siblings = [w.text for w in page.widgets[1:]]
                assert siblings == [t for t in TABS if t != page.name]
            # fixed slots: each label keeps the SAME x on every page
            x_by_label = {}
            for page in a.pages:
                for w in page.widgets:
                    assert (w.rect[1], w.rect[2], w.rect[3]) == (8, 24, 14)
                    x_by_label.setdefault(w.text, set()).add(w.rect[0])
            assert set(x_by_label) == set(TABS)
            for label, xs in x_by_label.items():
                assert len(xs) == 1, (
                    f"tab label {label!r} jumped between pages: x in {xs}"
                )
            # distinct-input gate: the deterministic band gives each
            # label its OWN slot (identical-x-for-all would be a broken
            # slot map, not a nav bar)
            assert x_by_label["STATUS"] == {8}
            assert x_by_label["ZONES"] == {34}
            assert x_by_label["LOG"] == {60}
            # the emitter still names each page by its depth-first tab
            spec = export_pixel_page_spec(a.build_doc())
            assert [pg["name"] for pg in spec["pages"]] == [
                "status", "zones", "log",
            ]

        def test_nav_bar_explicit_x_slots_wrong_claim_and_no_residue():
            a = Author(255, 255)
            slots = {"STATUS": 100, "ZONES": 130, "LOG": 160}
            p = a.page("STATUS")
            p.nav_bar(TABS, "STATUS", x_slots=slots)
            assert [w.rect[0] for w in p.widgets] == [100, 130, 160]
            # explicit mapping missing a label: refused before ANY
            # placement (no residue on the fresh page)
            p2 = a.page("OTHER")
            with pytest.raises(AuthorPageError):
                p2.nav_bar(TABS, "ZONES", x_slots={"STATUS": 8, "ZONES": 34})
            assert p2.widgets == [] and p2.first_tab_target is None
            # wrong active claim: page:status was already claimed by
            # page STATUS's depth-1 tab (two-state: claim exists first)
            assert a.pages[0].first_tab_target == "status"
            with pytest.raises(AuthorPageError):
                a.page("MIRROR").nav_bar(TABS, "STATUS")

        def test_nav_bar_failing_sibling_leaves_no_residue():
            """Atomicity: a failing sibling must not leave the active tab
            placed or the first-tab target claimed (validation runs
            BEFORE the first placement)."""
            a = Author(255, 255)
            p = a.page("STATUS")
            # overlapping sibling slots (ZONES collides with STATUS)
            with pytest.raises(AuthorGeometryError):
                p.nav_bar(
                    TABS, "STATUS",
                    x_slots={"STATUS": 8, "ZONES": 8, "LOG": 60},
                )
            assert p.widgets == [] and p.first_tab_target is None
            assert a._sym_seq == 0  # no symbols leaked into the library
            # duplicate labels: refused atomically
            p2 = a.page("ZONES")
            with pytest.raises(AuthorPageError):
                p2.nav_bar(["STATUS", "STATUS", "LOG"], "STATUS")
            assert p2.widgets == [] and p2.first_tab_target is None
            # invalid sibling_color: refused atomically
            p3 = a.page("LOG")
            with pytest.raises(AuthorError):
                p3.nav_bar(TABS, "STATUS", sibling_color=(999, 0, 0))
            assert p3.widgets == [] and p3.first_tab_target is None
            # valid retry after every failure path succeeds fully
            placed = p.nav_bar(TABS, "STATUS")
            assert len(placed) == 3 and p.first_tab_target == "status"

        # ------------------------------------------------------------------
        # 2. static default action: self-referencing boilerplate
        # ------------------------------------------------------------------
        def test_static_default_action_self_reference():
            a = Author(255, 255)
            p = a.page("STATUS")
            p.nav_bar(TABS, "STATUS")  # claims page:status as own target
            hdr = p.widget(
                "hdr", "STATUS OVERVIEW", rect=(8, 26, 110, 12), color=C_HEADER
            )
            card = p.widget(
                "card", "PANEL A", rect=(8, 42, 60, 80), color=C_CARD_A
            )
            txt = p.widget(
                "txt", "STATUS NOTE", rect=(8, 150, 110, 12), color=C_TEXT
            )
            # action=None auto-fills page:<own page target>
            for w in (hdr, card, txt):
                assert w.action == "page:status"
                assert w.name.endswith("__page_status")
            # explicit action always wins
            override = p.widget(
                "hdr", "ZONES LINK", "page:zones",
                rect=(8, 170, 110, 12), color=C_HEADER,
            )
            assert override.action == "page:zones"
            # interactive surface: tab/btn REQUIRE an explicit action
            with pytest.raises(AuthorNamingError):
                p.widget("tab", "NOTAB", rect=(140, 150, 24, 14))
            with pytest.raises(AuthorNamingError):
                p.widget("btn", "NOBTN", rect=(8, 190, 50, 16))
            # the explicit override targets page:zones — every nav
            # target must exist for the write-time dangling-target gate
            a.page("ZONES").nav_bar(TABS, "ZONES")
            a.page("LOG").nav_bar(TABS, "LOG")
            a.build_doc()  # every rung018 gate green over the sugar doc

        def test_static_default_fallback_page_name_without_tabs():
            a = Author(255, 255)
            p = a.page("SOLO")
            w = p.widget("txt", "ONLY NOTE", rect=(8, 8, 60, 12))
            # no nav bar claimed a target: the emitter's pageN fallback
            # name IS this page's target, so the self-reference resolves
            assert w.action == "page:page1"
            a.build_doc()  # not dangling under the emitter's naming rule

        # ------------------------------------------------------------------
        # 3. flow helpers: pure arithmetic; the gates stay the referee
        # ------------------------------------------------------------------
        def test_row_column_pure_arithmetic_distinct_rects():
            r = row([(60, 80), (60, 80)], 8, 42, gap=4)
            assert r == [(8, 42, 60, 80), (72, 42, 60, 80)]
            c = column([(12, 10), (12, 14)], 100, 8, gap=6)
            assert c == [(100, 8, 12, 10), (100, 24, 12, 14)]
            # distinct-input gate: distinct items -> distinct rects
            r2 = row([(10, 10), (20, 10), (30, 10)], 0, 0, gap=2)
            assert len(set(r2)) == 3
            assert [rect[0] for rect in r2] == [0, 12, 34]
            # malformed flow args are refused, not silently coerced
            with pytest.raises(AuthorError):
                row([], 0, 0)
            with pytest.raises(AuthorError):
                row([(10, 10)], 0, 0, gap=-1)

        def test_flow_rects_feed_widget_gates_green(tmp_path):
            a = Author(255, 200)
            p = a.page("MAIN")
            p.widget("tab", "MAIN", "page:main", rect=(8, 8, 24, 14))
            for i, rect in enumerate(row([(60, 40), (60, 40)], 8, 30, gap=4)):
                p.widget(
                    "card", f"PANEL {i}", rect=rect,
                    color=(60 + 20 * i, 60, 60),
                )
            for i, rect in enumerate(column([(110, 12), (110, 12)], 8, 80, gap=4)):
                p.widget("txt", f"LINE {i}", rect=rect)
            footer = p.footer_band(16)
            assert footer == (0, 184, 255, 16)
            p.widget("txt", "FOOTER NOTE", rect=(8, footer[1] + 2, 100, 12))
            a.build_doc()  # mailbox + disjointness + caps all green
            out = tmp_path / "flow.json"
            text = a.write_spec(out)
            assert out.exists()
            assert json.loads(text)["pages"][0]["name"] == "main"

        def test_disjointness_gate_still_referees_flow_layout():
            a = Author(255, 255)
            p = a.page("MAIN")
            p.widget("tab", "MAIN", "page:main", rect=(8, 8, 24, 14))
            rects = row([(60, 40), (60, 40)], 8, 30, gap=4)
            p.widget("card", "PANEL A", rect=rects[0])
            # the flow helpers compute legal rects, but a hand-placed
            # colliding widget is still refused: disjointness gate is
            # the referee (not the helpers)
            colliding = (rects[1][0] - 8, rects[1][1], 60, 40)
            assert colliding[0] + colliding[2] > rects[1][0]
            with pytest.raises(AuthorGeometryError):
                p.widget("card", "PANEL B", rect=colliding)

        def test_footer_band_rejects_at_255_boundary(tmp_path):
            # rung023 migration: h drops 255 -> 200 (WIN_H visible-window
            # law). The WIDTH-overflow assertions (x + w > 255) below stay
            # valid unchanged — the mailbox x cap remains 255; only the
            # height gate is new.
            a = Author(255, 200)
            p = a.page("MAIN")
            p.widget("tab", "MAIN", "page:main", rect=(8, 8, 24, 14))
            footer = p.footer_band(16)
            # 255 boundary: a footer row that OVERFLOWS the mailbox is
            # rejected (no silent wrap off-canvas); the first item fits
            overflowing = row([(120, 12), (120, 12)], 20, footer[1] + 2, gap=4)
            assert overflowing[-1][0] + overflowing[-1][2] > 255
            p.widget("card", "PANEL A", rect=overflowing[0])
            with pytest.raises(AuthorMailboxError):
                p.widget("card", "PANEL B", rect=overflowing[1])
            # the band itself refuses to exceed the surface
            with pytest.raises(AuthorMailboxError):
                p.footer_band(256)
            with pytest.raises(AuthorMailboxError):
                p.footer_band(0)
            a.build_doc()
            text = a.write_spec(tmp_path / "footer.json")
            assert json.loads(text)["pages"][0]["name"] == "main"

        # ------------------------------------------------------------------
        # 4. rung019 dogfood rewritten through the sugar -> SAME golden bytes
        # ------------------------------------------------------------------
        def _slot_map(active):
            # rung019 geometry: the ACTIVE tab sits at x=60, the two
            # siblings at 34 and 8 in tabs order after the active one
            order = [active] + [t for t in TABS if t != active]
            return dict(zip(order, [60, 34, 8]))

        def build_zone_manager_via_sugar():
            a = Author(255, 255)
            layout = [
                ("STATUS", "api:status.refresh"),
                ("ZONES", "api:zones.scan"),
                ("LOG", "api:log.export"),
            ]
            for label, api in layout:
                p = a.page(label)
                p.nav_bar(
                    TABS, label, x_slots=_slot_map(label),
                    color=C_SIBLING_TAB, active_color=C_ACTIVE_TAB,
                )
                panels = row([(60, 80), (60, 80)], 8, 42, gap=4)
                p.widget(
                    "hdr", label + " OVERVIEW",
                    rect=(8, 26, 110, 12), color=C_HEADER,
                )
                p.widget("card", "PANEL A", rect=panels[0], color=C_CARD_A)
                p.widget("card", "PANEL B", rect=panels[1], color=C_CARD_B)
                p.widget(
                    "btn", label + " ACTION", api,
                    rect=(8, 130, 50, 16), color=C_BUTTON,
                )
                p.widget(
                    "txt", label + " NOTE",
                    rect=(8, 150, 110, 12), color=C_TEXT,
                )
            return a

        def test_dogfood_rewrite_through_sugar_matches_golden_bytes(tmp_path):
            a = build_zone_manager_via_sugar()
            # two-state: the sugar build really produced the full doc
            assert len(a.pages) == 3
            assert sum(len(p.widgets) for p in a.pages) == 24
            text = a.write_spec(tmp_path / "sugar.json")
            assert os.path.exists(GOLDEN_PATH), (
                "rung019 golden fixture missing: "
                "tests/_fixtures/rung019_zone_manager_golden.json"
            )
            with open(GOLDEN_PATH, encoding="utf-8") as f:
                golden = f.read()
            assert text == golden, (
                "sugar path diverged from the explicit rung019 golden bytes"
            )
