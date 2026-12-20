"""rung032 — Author.scaffold(...) + Author.plan(...).

Deliverables (additive only; every existing golden master must stay
byte-stable):

  1. Author.scaffold(pages, *, title=None, **author_kwargs) — factory
     emitting a correct multi-page skeleton: for each page,
     nav_bar(tabs=pages, active=name) + one hdr widget. Guardrail
     (relay-pinned): DEFAULTS to Author(255, WIN_H) with WIN_H=200 —
     NOT (255, 255) — so scaffolded footer_band() calls never trip
     rung023's visible-window gate. Returns the Author. Everything
     lands through the normal widget() path: no cap bypass.
  2. Author.plan(targets) — declare the page:<target> set the document
     WILL contain. Once declared, widget() call-time checks reject a
     typo'd page:<x> target AT CALL TIME (AuthorTargetError, not at
     write_spec). Guardrail (relay-pinned): write_spec()'s
     dangling-target gate STAYS ACTIVE and fail-closed — a planned
     page that is never built still fails at write_spec.
  3. plan() is optional: documents without a plan behave exactly as
     today (the call-time check is a no-op when no plan is declared).

RED-first idiom (lane rule [10]): on the unpatched tree the classmethod
and method do not exist (AttributeError inside the test body ->
failure, rc=1) — never a collection error (rc=2): only existing public
names are imported at module scope.
"""

import pytest

import flashx_author as fx
from flashx_author import (
    Author,
    AuthorCapError,
    AuthorTargetError,
    WIN_H,
)

PAGES = ["status", "zones", "report"]


def _extra_stack(page, k):
    """A disjoint txt widget low on the page (below hdr, above footer)."""
    return page.widget("txt", f"lbl{k}", rect=(4, 40 + k * 8, 40, 6))


# ----------------------------------------------------------------------
# scaffold
# ----------------------------------------------------------------------
class TestScaffold:
    def test_scaffold_three_pages_green_and_default_dims(self, tmp_path):
        a = Author.scaffold(PAGES)
        # guardrail (relay-pinned): default dims are (255, WIN_H=200),
        # NOT (255, 255)
        assert WIN_H == 200
        assert (a.w, a.h) == (255, WIN_H)
        assert len(a.pages) == 3
        for name, page in zip(PAGES, a.pages):
            # nav_bar(tabs=pages, active=name) = 3 tabs + 1 hdr widget
            assert len(page.widgets) == 4
            tabs = [w for w in page.widgets if w.prefix == "tab"]
            assert len(tabs) == 3
            # active tab is FIRST in depth order on every page
            assert tabs[0].text == name
            assert tabs[0].inst.depth == 1
            assert [w.prefix for w in page.widgets][3] == "hdr"
        # full gate leg runs green end-to-end (write_spec -> gates -> emit)
        out = tmp_path / "scaffold.json"
        emitted = a.write_spec(out)
        assert out.stat().st_size > 0
        assert '"page:report"' in emitted

    def test_scaffold_footer_band_y_safe_after_scaffold(self, tmp_path):
        a = Author.scaffold(PAGES)
        rect = a.pages[0].footer_band(16)
        assert rect == (0, a.h - 16, a.w, 16)
        assert rect[1] >= 0
        assert rect[1] + rect[3] <= WIN_H
        # a widget placed INSIDE the footer band still passes every gate
        _extra_stack(a.pages[0], 0)
        a.pages[0].widget("txt", "foot", rect=(4, rect[1] + 2, 60, 10))
        out = tmp_path / "footer.json"
        a.write_spec(out)
        assert out.stat().st_size > 0

    def test_scaffold_caps_still_enforced_doc_total(self):
        a = Author.scaffold(PAGES)
        before = sum(len(p.widgets) for p in a.pages)
        assert before == 12  # 3 pages x (3 nav tabs + 1 hdr)
        # 30 more widgets via the normal widget() path: 14 per page is
        # under the per-page cap but 12 + 30 = 42 > 32 doc-total
        for i in range(30):
            _extra_stack(a.pages[i % 3], i // 3)
        with pytest.raises(AuthorCapError):
            a.build_doc()


# ----------------------------------------------------------------------
# plan
# ----------------------------------------------------------------------
class TestPlan:
    def test_planned_typo_rejected_at_widget_call_time(self):
        a = Author(255, WIN_H)
        a.plan(["status", "zones"])
        page = a.page("status")
        # typo'd target fails HERE, at widget() call time — not at
        # write_spec
        with pytest.raises(AuthorTargetError):
            page.widget("btn", "Go", "page:statuz", rect=(0, 40, 20, 10))

    def test_planned_target_accepted_but_unbuilt_page_still_fails_write(
            self, tmp_path):
        a = Author(255, WIN_H)
        a.plan(["status", "zones"])
        page = a.page("status")
        # the PLANNED target itself is legal at call time
        page.widget("btn", "Z", "page:zones", rect=(0, 40, 20, 10))
        # guardrail (relay-pinned): forgetting to build the planned
        # "zones" page STILL fails at write_spec — plan() is an
        # early-warning, never a bypass (fail-closed)
        with pytest.raises(AuthorTargetError):
            a.write_spec(tmp_path / "dangling.json")

    def test_undeclared_but_defined_target_stays_legal(self, tmp_path):
        a = Author(255, WIN_H)
        a.plan(["status", "zones"])
        # "zones" is never planned-mentioned as built, but the page IS
        # defined below -> the cross-reference is legal
        a.page("status").nav_bar(["status", "zones"], "status")
        a.page("zones").nav_bar(["status", "zones"], "zones")
        out = tmp_path / "defined.json"
        a.write_spec(out)
        assert out.stat().st_size > 0

    def test_no_plan_declared_behavior_unchanged(self, tmp_path):
        # plan() is optional: byte-identical spec whether or not a plan
        # covering exactly the referenced targets was declared
        def build(plan_it):
            a = Author(255, WIN_H)
            if plan_it:
                a.plan(["status", "zones"])
            a.page("status").nav_bar(["status", "zones"], "status")
            a.page("zones").nav_bar(["status", "zones"], "zones")
            return a

        out_plain = tmp_path / "noplan.json"
        out_planned = tmp_path / "planned.json"
        build(False).write_spec(out_plain)
        build(True).write_spec(out_planned)
        assert out_plain.read_bytes() == out_planned.read_bytes()

    def test_api_actions_unaffected_by_plan(self, tmp_path):
        a = Author(255, WIN_H)
        a.plan(["status", "zones"])
        # api:<endpoint> actions are outside the plan law entirely
        a.page("status").widget(
            "txt", "ping", action="api:ping", rect=(0, 40, 20, 10))
        out = tmp_path / "api.json"
        a.write_spec(out)
        assert out.stat().st_size > 0
