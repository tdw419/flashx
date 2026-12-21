"""rung035 — app_slot nesting sugar + AuthorClearRectError names uncovered rects.

Two measured-friction remedies, information and sugar only (no new gates):

1. The MAX_CLR failure message now NAMES the uncovered rect footprints,
   deduped, grouped by the source pages that carry them — the author no
   longer hand-diffs every page's rect set to find the culprits. The
   existing str() prefix stays byte-stable (rung031 snapshot asserts
   startswith) and the fix hint stays last.
2. page.app_slot(app, rect) emits the exact rung447 nesting contract in
   one call: btn 'OPEN <label>' -> api:wm.open.<app>, btn 'CLOSE <label>'
   -> api:wm.close.<app>, card 'SLOT:<app>' at rect. Everything lands
   through widget(), so every existing gate (mailbox, per-page AABB
   disjointness, caps, pool) applies unchanged — no gate is bypassed.

RED-leg discipline (lane rule [10]): flashx_author is an established
package, so on the UNPATCHED tree these tests fail with real assertion /
attribute failures (pytest rc=1), never a collection error.
"""

import importlib.util
import os
import re
import sys

import pytest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_REPO_ROOT, "src")

_HAS_FX = importlib.util.find_spec("flashx_author") is not None

if _HAS_FX:
    if _SRC not in sys.path:
        sys.path.insert(0, _SRC)
    import flashx_author as fx

RED = "RED leg: flashx_author absent on unpatched tree (rung035)"

# 9 distinct cross-page footprints (carried by BOTH foreign pages) exceed
# MAX_CLR=8 against the tiny dock page; identical footprints dedupe.
UNCOVERED = [
    (10 + (j % 3) * 30, 40 + (j // 3) * 20, 20, 10) for j in range(9)
]


def test_red_leg_module_present():
    if not _HAS_FX:
        assert False, RED


# ----------------------------------------------------------------------
# Deliverable 2: page.app_slot sugar
# ----------------------------------------------------------------------
def test_app_slot_emits_exact_rung447_contract():
    if not _HAS_FX:
        pytest.fail(RED, pytrace=False)
    a = fx.Author(255, 200)
    p = a.page("apps")
    open_w, close_w, slot = p.app_slot("pixel_calc", (8, 40, 120, 60))
    # exact actions and texts (the three strings rung447 demands)
    assert open_w.prefix == "btn"
    assert open_w.text == "OPEN pixel_calc"
    assert open_w.action == "api:wm.open.pixel_calc"
    assert close_w.prefix == "btn"
    assert close_w.text == "CLOSE pixel_calc"
    assert close_w.action == "api:wm.close.pixel_calc"
    assert slot.prefix == "card"
    assert slot.text == "SLOT:pixel_calc"
    # the card IS the dock rect
    assert slot.rect == (8, 40, 120, 60)
    # buttons and slot land pairwise disjoint (distinct, verifiable rects)
    rects = [open_w.rect, close_w.rect, slot.rect]
    for i in range(3):
        for j in range(i + 1, 3):
            assert not fx._overlap(rects[i], rects[j])
    # all three land through widget(): the whole gate stack ran, doc builds
    assert len(p.widgets) == 3
    a.build_doc()


def test_app_slot_label_default_and_override():
    if not _HAS_FX:
        pytest.fail(RED, pytrace=False)
    a = fx.Author(255, 200)
    p = a.page("apps")
    open_w, close_w, _slot = p.app_slot("notes", (8, 40, 120, 60))
    assert open_w.text == "OPEN notes"
    assert close_w.text == "CLOSE notes"
    q = a.page("apps2")
    open_w2, close_w2, slot2 = q.app_slot("notes", (8, 40, 120, 60),
                                          label="NOTES")
    assert open_w2.text == "OPEN NOTES"
    assert close_w2.text == "CLOSE NOTES"
    assert open_w2.action == "api:wm.open.notes"
    assert close_w2.action == "api:wm.close.notes"
    assert slot2.text == "SLOT:notes"


def test_app_slot_refuses_bad_app_name_at_call_time():
    if not _HAS_FX:
        pytest.fail(RED, pytrace=False)
    a = fx.Author(255, 200)
    p = a.page("apps")
    for bad in ("pixel calc", "", "pixel__calc", "calc!", "ca lc"):
        with pytest.raises(fx.AuthorError) as exc:
            p.app_slot(bad, (8, 40, 120, 60))
        # refuse at call time with the teaching gate tag
        assert exc.value.gate == "app_slot", bad
        # fail-closed: no residue (nothing placed for a bad app name)
        assert len(p.widgets) == 0, bad


def test_app_slot_overlap_fails_closed_through_existing_gate():
    if not _HAS_FX:
        pytest.fail(RED, pytrace=False)
    a = fx.Author(255, 200)
    p = a.page("apps")
    # a pre-existing widget ON the dock rect: the card must refuse
    p.widget("card", "EXISTING", rect=(8, 40, 120, 60))
    with pytest.raises(fx.AuthorGeometryError):
        p.app_slot("pixel_calc", (8, 40, 120, 60))
    assert len(p.widgets) == 1


def test_app_slot_needs_headroom_above_dock():
    if not _HAS_FX:
        pytest.fail(RED, pytrace=False)
    a = fx.Author(255, 200)
    p = a.page("apps")
    # a dock at y=0 leaves no room for the button strip above it
    with pytest.raises(fx.AuthorError) as exc:
        p.app_slot("pixel_calc", (8, 0, 120, 60))
    assert exc.value.gate == "app_slot"
    assert len(p.widgets) == 0


# ----------------------------------------------------------------------
# Deliverable 1: AuthorClearRectError names the uncovered rects
# ----------------------------------------------------------------------
def _max_clr_document():
    a = fx.Author(255, 200)
    a.page("dock").widget("text", "r", rect=(0, 0, 10, 10))
    for name in ("fleet", "queue"):
        p = a.page(name)
        for j, (x, y, w, h) in enumerate(UNCOVERED):
            p.widget("text", f"r{j}", rect=(x, y, w, h))
    return a


def test_clear_rect_error_prefix_stays_stable(tmp_path):
    if not _HAS_FX:
        pytest.fail(RED, pytrace=False)
    a = _max_clr_document()
    # 9 footprints x 2 foreign pages (no dedup in the COUNT — compiler
    # parity); the dock rect is uncovered on fleet and queue alike.
    assert a.clear_rect_counts() == [18, 1, 1]
    with pytest.raises(fx.AuthorClearRectError) as exc:
        a.write_spec(tmp_path / "doc.json")
    msg = str(exc.value)
    # OLD prefix byte-stable (rung031 snapshot assertion shape)
    assert msg.startswith(
        "page 0 ('dock'): 18 clear rects from other pages exceed MAX_CLR=8"
    )
    # the fix hint stays LAST
    assert msg.rstrip().endswith(
        "align widget footprints across pages so fewer clear rects "
        "are needed)"
    )
    assert not (tmp_path / "doc.json").exists()


def test_clear_rect_error_names_exact_uncovered_rects_and_pages(tmp_path):
    if not _HAS_FX:
        pytest.fail(RED, pytrace=False)
    a = _max_clr_document()
    with pytest.raises(fx.AuthorClearRectError) as exc:
        a.write_spec(tmp_path / "doc.json")
    msg = str(exc.value)
    # every distinct footprint is named, in (x,y,w,h) form
    for x, y, w, h in UNCOVERED:
        assert f"({x},{y},{w},{h})" in msg
    # source pages are named; identical footprints cite once per distinct
    # rect with BOTH carrying pages
    assert "'fleet'" in msg and "'queue'" in msg
    group_line = [ln for ln in msg.splitlines()
                  if ln.strip().startswith("from 'fleet','queue':")]
    assert len(group_line) == 1
    # 9 distinct footprints, each cited exactly once (the trailing fix
    # hint rides the same line, so match rect tuples explicitly)
    cited = re.findall(r"\(\d+,\d+,\d+,\d+\)", group_line[0])
    assert cited == [f"({x},{y},{w},{h})" for x, y, w, h in sorted(UNCOVERED)]
    # detail comes AFTER the stable prefix sentence
    assert msg.index("uncovered rects") > msg.index("MAX_CLR=8")


def test_clear_rect_uncovered_helper_groups_by_carrying_pages():
    if not _HAS_FX:
        pytest.fail(RED, pytrace=False)
    a = _max_clr_document()
    groups = a.clear_rect_uncovered(0)
    assert len(groups) == 1  # all 9 footprints carried by the same 2 pages
    pnames, rects = groups[0]
    assert pnames == ("fleet", "queue")
    assert sorted(rects) == sorted(UNCOVERED)
    # fleet's own uncovered set: the tiny dock rect (not contained in any
    # of fleet's widgets)
    fleet_groups = a.clear_rect_uncovered(1)
    assert fleet_groups == [(("dock",), [(0, 0, 10, 10)])]


def test_agent_contract_renders_nesting_lines_and_matches_disk():
    if not _HAS_FX:
        pytest.fail(RED, pytrace=False)
    rendered = fx.render_agent_contract()
    # the nesting contract is documented
    assert "app_slot" in rendered
    assert "api:wm.open." in rendered and "api:wm.close." in rendered
    assert "SLOT:" in rendered
    assert "own VM budget" in rendered
    # regeneration command reproduces docs/AGENT_CONTRACT.md byte-exactly
    path = os.path.join(_REPO_ROOT, "docs", "AGENT_CONTRACT.md")
    with open(path, "r", encoding="utf-8") as fh:
        on_disk = fh.read()
    assert rendered == on_disk
