"""rung038 — flashx_author.budget_from_spec: capacity from a spec export.

Locked contract 1 (Arc 3 batch): budget_from_spec(spec: dict) -> dict
consumes the dict emitted by flashx_ir.export_pixel_page.
export_pixel_page_spec(doc) and returns EXACTLY the Author.budget()
dict shape, derived through the SAME module-level pool/clear-rect
helpers Author.budget() uses (no duplicated literals). It REPORTS
capacity — it never raises on over-cap input.

RED-LEG (lane rule [10]): on unpatched HEAD flashx_author has NO
budget_from_spec — every test here hits its explicit RED-leg fail
(pytest rc=1, named assertion), never a collection error (rc=2).
"""

import importlib.util

import pytest

fx = pytest.importorskip("flashx_author")
from flashx_author import (  # noqa: E402
    Author,
    AuthorError,
    AuthorPoolError,
)

HAS_RUNG038 = importlib.util.find_spec("flashx_author") is not None and hasattr(
    fx, "budget_from_spec"
)


def _require_rung038():
    if not HAS_RUNG038:
        pytest.fail(
            "rung038 RED leg: flashx_author.budget_from_spec is absent on "
            "this tree (unpatched HEAD) — expected RED (rc=1), rc=2 refused"
        )


def _two_page_doc():
    """Fixed multi-page fixture: 2 pages, 5 widgets, 3 distinct actions,
    2 api: endpoints, cross-page overlap so clr counts are non-trivial
    (the exact rung026 budget-test shape, so the expected numbers are
    independently known from the rung026 receipt)."""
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


class TestParity:
    """Gate 1: budget_from_spec(export_pixel_page_spec(doc)) == Author.budget()."""

    def test_parity_exact_dict_equality_multi_page(self):
        _require_rung038()
        from flashx_ir.export_pixel_page import export_pixel_page_spec

        a = _two_page_doc()
        spec = export_pixel_page_spec(a._doc)
        assert fx.budget_from_spec(spec) == a.budget()

    def test_parity_exact_values_not_tautology(self):
        """ANTI-TAUTOLOGY: assert the fixture's known numbers, not just
        that two calls agree — a broken reader that returns {} for every
        input must fail here."""
        _require_rung038()
        from flashx_ir.export_pixel_page import export_pixel_page_spec

        a = _two_page_doc()
        spec = export_pixel_page_spec(a._doc)
        b = fx.budget_from_spec(spec)
        assert b["pages"] == 2
        assert b["widgets"] == {"used": 5, "max": fx.MAX_WIDGETS_DOC_TOTAL}
        assert b["actions"] == {"used": 3, "max": fx.MAX_ACTIONS}
        assert b["api_endpoints"] == {"used": 2, "max": fx.MAX_API_ENDPOINTS}
        # pool: alpha+alpha+beta+beta+alpha = 23 (NO dedup) + ep.one(6)
        # + ep.two(6) stripped endpoint bytes (deduped) = 35.
        assert b["pool_bytes"] == {"used": 35, "max": fx.POOL_CAP}
        assert b["clear_rects_per_page"] == [0, 1]
        assert b["max_clear_rects"] == fx.MAX_CLR

    def test_parity_zero_widget_document(self):
        """Parity at the floor: one page, no widgets. (A page-less
        Author exports one EMPTY shell page — page_count floor 1 in the
        emitter — so the true zero-state of the spec representation is
        one empty page, and parity is measured against that.)"""
        _require_rung038()
        from flashx_ir.export_pixel_page import export_pixel_page_spec

        a = Author(255, 200)
        a.page("solo")
        spec = export_pixel_page_spec(a._doc)
        assert spec["pages"] == [{"name": "page1", "skipped": 0, "widgets": []}]
        assert spec["actions"] == []
        b = fx.budget_from_spec(spec)
        assert b == a.budget()
        assert b["pages"] == 1 and b["widgets"]["used"] == 0
        assert b["pool_bytes"]["used"] == 0
        assert b["clear_rects_per_page"] == [0]

    def test_distinct_inputs_distinct_outputs(self):
        """DISTINCT-INPUT GATE: >=3 distinct pool_bytes.used values for
        distinct inputs (a budget_from_spec that maps everything to one
        shape is a broken reader, not a pass)."""
        _require_rung038()
        from flashx_ir.export_pixel_page import export_pixel_page_spec

        used = set()
        for text in ("a", "abcd", "abcdefgh"):
            a = Author(255, 200)
            a.page("solo").widget("text", text, rect=(8, 40, 40, 12))
            b = fx.budget_from_spec(export_pixel_page_spec(a._doc))
            used.add(b["pool_bytes"]["used"])
        assert len(used) >= 3, used
        assert used == {1, 4, 8}


class TestShapeAndOverCap:
    """Locked shape + gate 2: over-cap reporting never raises."""

    def test_shape_exactly_author_budget_keys(self):
        _require_rung038()
        from flashx_ir.export_pixel_page import export_pixel_page_spec

        a = _two_page_doc()
        b = fx.budget_from_spec(export_pixel_page_spec(a._doc))
        assert list(b.keys()) == list(a.budget().keys())
        assert set(b.keys()) == {
            "pages", "widgets", "actions", "api_endpoints",
            "pool_bytes", "clear_rects_per_page", "max_clear_rects",
        }

    def test_over_cap_pool_reports_without_raising(self):
        """Gate 2: pool bytes > POOL_CAP -> used > max in the report, no
        exception; the Author's own write_spec gate still raises."""
        _require_rung038()
        import tempfile

        from flashx_ir.export_pixel_page import export_pixel_page_spec

        a = Author(255, 200)
        p1 = a.page("home")
        # 5 x 300 ascii bytes of widget text = 1500 > POOL_CAP=1024
        for i in range(5):
            p1.widget("text", "w" * 300, rect=(8, 40 + i * 20, 60, 12))
        p2 = a.page("settings")
        p2.widget("text", "end", action="api:ep", rect=(8, 40, 60, 12))
        assert a.budget()["pool_bytes"]["used"] > fx.POOL_CAP

        spec = export_pixel_page_spec(a._doc)
        b = fx.budget_from_spec(spec)  # must NOT raise
        assert b["pool_bytes"]["used"] > b["pool_bytes"]["max"]
        assert b["pool_bytes"]["used"] == a.budget()["pool_bytes"]["used"]

        # Author's own gate is unchanged: write_spec still refuses.
        with tempfile.TemporaryDirectory(prefix="flashx_fuzz_") as td:
            with pytest.raises(AuthorError) as excinfo:
                a.write_spec(td + "/doc.json")
        assert isinstance(excinfo.value, AuthorPoolError)
        assert "POOL_CAP" in str(excinfo.value)

    def test_over_cap_clear_rects_reports_without_raising(self):
        """used > max reporting for the clr ratio too (MAX_CLR=8)."""
        _require_rung038()
        from flashx_ir.export_pixel_page import export_pixel_page_spec

        a = Author(255, 200)
        p1 = a.page("home")
        # page 0 owns a tiny footprint; 10 small widgets on page 1 are
        # NOT contained in it -> page 0 sees 10 cross-page clear rects
        # > MAX_CLR=8 (subset rule, boundary equality counts as covered).
        p1.widget("text", "tiny", rect=(0, 0, 5, 5))
        p2 = a.page("settings")
        for i in range(10):
            p2.widget("text", "w%d" % i, rect=(10 + i * 10, 10, 8, 8))
        b = fx.budget_from_spec(export_pixel_page_spec(a._doc))
        assert b["clear_rects_per_page"][0] > b["max_clear_rects"]
        assert a.budget() == b
