"""rung026 — grid() layout helper + Author.budget() & check --budget.

Adds deterministic 2D grid placement (row/column's 2D sibling, rung020)
and a live capacity report across every compiler-parity cap (rung023/
rung024: MAX_WIDGETS=32 doc-total, MAX_ACTIONS=16, MAX_API_ENDPOINTS=8,
POOL_CAP=1024, MAX_CLR=8) so authors and AI agents see exact headroom
BEFORE hitting any cap.

RED-first idiom (lane rule [10]): the module-level import stays to
EXISTING public names only; the not-yet-existing grid/budget are reached
via attribute access gated by an explicit assert-False RED leg, so the
unpatched tree fails with pytest rc=1 (assertion), never rc=2.
"""

import json
import os
import subprocess
import sys
import tempfile

import pytest

import flashx_author as fx
from flashx_author import Author, AuthorError

_SRC = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"
)


def _require_rung026():
    """RED leg: rc=1 (assertion), never rc=2 (collection error)."""
    if not hasattr(fx, "grid"):
        pytest.fail("RED leg: flashx_author.grid is missing (unpatched tree)")
    if not hasattr(Author, "budget"):
        pytest.fail("RED leg: Author.budget is missing (unpatched tree)")


# ----------------------------------------------------------------------
# grid(): deterministic row-major placement
# ----------------------------------------------------------------------
def test_grid_row_major_exact_coords_and_widget_gates(tmp_path):
    _require_rung026()
    rects = fx.grid(2, 3, 50, 20, 8, 30, gap_x=4, gap_y=6)
    # exact row-major coordinates: r outer, c inner
    expected = [
        (8, 30, 50, 20), (62, 30, 50, 20),      # row 0
        (8, 56, 50, 20), (62, 56, 50, 20),      # row 1 (y + 20 + 6)
        (8, 82, 50, 20), (62, 82, 50, 20),      # row 2 (y + 2*(26))
    ]
    assert len(rects) == 6                       # non-zero activity
    assert rects == expected
    # pairwise disjoint (exact AABB, the SDK's own geometry law)
    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            ax, ay, aw, ah = rects[i]
            bx, by, bw, bh = rects[j]
            assert ax + aw <= bx or bx + bw <= ax or \
                ay + ah <= by or by + bh <= ay, (rects[i], rects[j])
    # the referee: widget() gates accept every grid rect; the full
    # write_spec() leg (all gates + pinned emitter) runs green
    author = Author(255, 200)
    page = author.page("grid")
    placed = [page.widget("text", "cell", rect=r) for r in rects]
    assert len(placed) == 6
    out = os.path.join(str(tmp_path), "grid.json")
    author.write_spec(out)
    assert os.path.getsize(out) > 0


def test_grid_zero_gap_default_and_single_cell():
    _require_rung026()
    assert fx.grid(1, 1, 40, 10, 0, 0) == [(0, 0, 40, 10)]
    assert fx.grid(3, 1, 10, 5, 2, 3) == [
        (2, 3, 10, 5), (12, 3, 10, 5), (22, 3, 10, 5)
    ]


@pytest.mark.parametrize("kwargs", [
    {"cols": 0}, {"rows": -1}, {"cell_w": 0}, {"cell_h": 0},
    {"gap_x": -1}, {"gap_y": -1},
    {"cols": True}, {"rows": False}, {"cell_w": True},
    {"gap_x": False}, {"gap_y": True}, {"x": True}, {"y": False},
    {"cols": 2.0}, {"rows": "2"},
])
def test_grid_rejects_invalid_args(kwargs):
    _require_rung026()
    base = {"cols": 2, "rows": 2, "cell_w": 10, "cell_h": 10,
            "x": 0, "y": 0}
    base.update(kwargs)
    with pytest.raises(AuthorError):
        fx.grid(**base)


# ----------------------------------------------------------------------
# Author.budget(): live capacity across every compiler limit
# ----------------------------------------------------------------------
def _colored_doc():
    """2 pages, 5 widgets (2 colored), 4 distinct actions, 2 api: eps,
    repeated widget text (NO text dedup) and a repeated api: endpoint
    (endpoint dedup) — exactly the rung023 pool-law shape."""
    a = Author(255, 200)
    p1 = a.page("home")
    p1.widget("text", "alpha", rect=(8, 40, 60, 12), color=(10, 20, 30))
    p1.widget("text", "alpha", rect=(8, 60, 60, 12))
    p1.widget("text", "beta", action="api:ep.one", rect=(8, 80, 60, 12))
    p2 = a.page("settings")
    p2.widget("text", "beta", action="api:ep.two", rect=(8, 40, 60, 12))
    p2.widget("text", "alpha", action="api:ep.one",
              rect=(8, 60, 60, 12), color=(0, 255, 0))
    return a


def test_budget_empty_then_exact_after_build():
    _require_rung026()
    a = Author(255, 200)
    before = a.budget()
    assert before["pages"] == 0
    assert before["widgets"]["used"] == 0
    assert before["pool_bytes"]["used"] == 0
    assert before["clear_rects_per_page"] == []
    assert before["actions"]["used"] == 0
    assert before["api_endpoints"]["used"] == 0

    doc = _colored_doc()
    b = doc.budget()
    assert b["pages"] == 2
    assert b["widgets"] == {"used": 5, "max": fx.MAX_WIDGETS_DOC_TOTAL}
    # page() auto-registers the first-tab action (page:page1) alongside
    # api:ep.one/api:ep.two — 3 distinct actions, live from _actions.
    assert b["actions"] == {"used": 3, "max": fx.MAX_ACTIONS}
    assert b["api_endpoints"] == {"used": 2, "max": fx.MAX_API_ENDPOINTS}
    # pool: alpha(5)+alpha(5)+beta(4)+beta(4)+alpha(5) = 23 widget-text
    # bytes (NO dedup — 'alpha' counted twice, 'beta' twice) +
    # ep.one(6)+ep.two(6) = 12 stripped endpoint bytes (deduped) = 35.
    # This is the compiler's exact pool_add byte count (rung023 parity).
    assert b["pool_bytes"] == {"used": 35, "max": fx.POOL_CAP}
    # page 0's rects are contained in page 0 (self-cover) and page 1's
    # rects are contained in page 1 except page 0's (8, 80, 60, 12):
    assert b["clear_rects_per_page"] == [0, 1]
    assert b["max_clear_rects"] == fx.MAX_CLR
    # colors ride along and do not perturb the counts
    assert any(w.color is not None for p in doc.pages for w in p.widgets)


def test_budget_pool_bytes_tracks_single_widget_delta():
    _require_rung026()
    a = Author(255, 200)
    page = a.page("solo")
    page.widget("text", "abc", rect=(8, 40, 40, 12))
    base = a.budget()["pool_bytes"]["used"]
    assert base == 3
    page.widget("text", "wxyz", rect=(8, 60, 40, 12))
    after = a.budget()["pool_bytes"]["used"]
    assert after == base + 4   # exact per-widget delta, no dedup


# ----------------------------------------------------------------------
# check --budget CLI
# ----------------------------------------------------------------------
SCRIPT_OK = '''\
from flashx_author import Author


def build():
    a = Author(255, 200)
    p1 = a.page("home")
    p1.widget("text", "alpha", rect=(8, 40, 60, 12))
    p1.widget("text", "beta", action="api:ep.one", rect=(8, 60, 60, 12))
    p2 = a.page("settings")
    p2.widget("text", "gamma", action="api:ep.two",
              rect=(8, 40, 60, 12), color=(255, 0, 0))
    p2.widget("text", "delta", rect=(8, 60, 60, 12))
    return a
'''

SCRIPT_FAIL = '''\
from flashx_author import Author


def build():
    a = Author(240, 240)
    page = a.page("dup")
    page.widget("text", "one", rect=(8, 40, 40, 12))
    page.widget("text", "two", rect=(8, 40, 40, 12))  # overlaps: FAIL
    return a
'''


def _run_cli(args, cwd):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(_SRC) + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-m", "flashx_author"] + list(args),
        capture_output=True, text=True, timeout=60,
        cwd=str(cwd), env=env,
    )


def _budget_from_script(script_path):
    """In-process budget: load the script module, call build().budget()."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("_rung026_script",
                                                  str(script_path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.build().budget()


class TestCheckBudgetCli:
    def test_without_budget_output_unchanged_single_line(self, tmp_path):
        script = tmp_path / "ok.py"
        script.write_text(SCRIPT_OK)
        proc = _run_cli(["check", str(script)], cwd=tmp_path)
        assert proc.returncode == 0
        assert proc.stdout.splitlines() == ["OK 2/4"]

    def test_with_budget_ok_line_then_exact_json(self, tmp_path):
        script = tmp_path / "ok.py"
        script.write_text(SCRIPT_OK)
        proc = _run_cli(["check", str(script), "--budget"], cwd=tmp_path)
        assert proc.returncode == 0
        lines = proc.stdout.splitlines()
        assert lines[0] == "OK 2/4"
        assert len(lines) == 2                      # exactly one extra line
        budget = _budget_from_script(script)
        # byte-for-byte deterministic serialization + equal content
        assert lines[1] == json.dumps(budget, sort_keys=True)
        assert json.loads(lines[1]) == budget
        assert json.loads(lines[1])["widgets"]["used"] == 4
        assert json.loads(lines[1])["pool_bytes"]["used"] == 31
        # alpha(5)+beta(4)+gamma(5)+delta(5)=19 text + ep.one(6)+ep.two(6)=12

    def test_with_budget_on_failure_no_json(self, tmp_path):
        script = tmp_path / "fail.py"
        script.write_text(SCRIPT_FAIL)
        proc = _run_cli(["check", str(script), "--budget"], cwd=tmp_path)
        assert proc.returncode == 1
        lines = proc.stdout.splitlines()
        assert len(lines) == 1
        assert lines[0].startswith("FAIL ")
