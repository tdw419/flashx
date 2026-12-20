"""rung024 — MAX_CLR=8 cross-page damage-clear gate (compiler-crash parity).

Grounded in the Tier 3 compile receipt (docs/TIER3_COMPILE_RECEIPT.md)
and pixel_page_compile.py:297-309: for each page, every widget rect on
an OTHER page that is not contained (subset) in any rect of THIS page
is a "clear rect"; a page needing more than MAX_CLR=8 clear rects
crashes the compiler with SystemExit. This gate closes the last
compiler-crash parity gap at author time.

RED-first idiom (lane rule [10]): on the unpatched tree the rung024
API does not exist; _require_rung024() branches on hasattr and calls
pytest.fail -> assertion failure (rc=1), never a collection error
(rc=2). Real assertions run only once the API exists.
"""

import pytest

import flashx_author as fx
from flashx_author import Author


# ----------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------
def _require_rung024():
    """RED leg: explicit assert-False when the rung024 API is absent."""
    missing = (
        not hasattr(fx, "MAX_CLR")
        or not hasattr(fx, "AuthorClearRectError")
        or not hasattr(Author, "clear_rect_counts")
    )
    if missing:
        pytest.fail(
            "RED (unpatched tree): rung024 API missing — expected "
            "flashx_author.MAX_CLR / AuthorClearRectError / "
            "Author.clear_rect_counts"
        )


def _page(author, name=None):
    return author.page(name or f"p{len(author.pages) + 1}")


def _rects_page(author, rects, name=None, text="w"):
    """One page holding `rects` as disjoint 'text' widgets."""
    p = _page(author, name)
    for i, r in enumerate(rects):
        p.widget("text", f"{text}{i}", rect=r)
    return p


# ----------------------------------------------------------------------
# 1. exports + pure counting
# ----------------------------------------------------------------------
def test_max_clr_exported_at_8():
    _require_rung024()
    assert fx.MAX_CLR == 8


def test_clear_rect_error_hierarchy():
    _require_rung024()
    assert issubclass(fx.AuthorClearRectError, fx.AuthorGeometryError)
    assert issubclass(fx.AuthorClearRectError, fx.AuthorError)


def test_single_page_doc_counts_zero():
    _require_rung024()
    a = Author(255, 200)
    _rects_page(a, [(0, 0, 100, 14), (0, 20, 100, 14)])
    assert a.clear_rect_counts() == [0]


def test_identical_footprints_three_pages_all_zero_and_write_spec_ok(tmp_path):
    _require_rung024()
    rects = [(0, 0, 100, 14), (0, 20, 100, 14), (120, 0, 100, 14)]
    a = Author(255, 200)
    for _ in range(3):
        _rects_page(a, rects)
    assert a.clear_rect_counts() == [0, 0, 0]
    out = a.write_spec(tmp_path / "doc.json")
    assert out and (tmp_path / "doc.json").exists()


def test_subset_boundary_equality_counts_as_covered():
    _require_rung024()
    a = Author(255, 200)
    _rects_page(a, [(10, 10, 20, 10)], name="small")   # page A
    _rects_page(a, [(10, 10, 30, 20)], name="large")   # page B covers A
    counts = a.clear_rect_counts()
    # page B (pi=1): A's rect is subset of B's rect (boundary equality
    # r.x == s.x and r.x + r.w == s.x + s.w) -> covered -> 0 clear rects
    assert counts[1] == 0
    # page A (pi=0): B's larger rect is NOT contained in A's smaller
    # rect -> 1 clear rect (nonzero: two-state gate, not a tautology)
    assert counts[0] == 1


def test_uncovered_rects_count_individually_no_dedup():
    _require_rung024()
    a = Author(255, 200)
    _rects_page(a, [(0, 150, 40, 20)], name="one")
    # identical rects cannot share a page (per-page disjointness gate),
    # so the duplicate records live on two OTHER pages: the compiler's
    # loop counts every record r in others not contained in any s in
    # mine — no dedup, so page "one" sees 2 clear rects
    _rects_page(a, [(0, 0, 100, 14)], name="dupA")
    _rects_page(a, [(0, 0, 100, 14)], name="dupB")
    counts = a.clear_rect_counts()
    assert counts[0] == 2  # identical footprints counted individually
    assert counts[1] == 1  # dupB's rect IS covered; "one"'s rect is NOT
    assert counts[2] == 1


# ----------------------------------------------------------------------
# 2. exact boundary: 8 passes, 9 rejects
# ----------------------------------------------------------------------
def test_eight_uncovered_rects_pass_write_spec(tmp_path):
    _require_rung024()
    a = Author(255, 200)
    _rects_page(a, [(0, 150, 40, 20)], name="far")  # covers nothing below
    _rects_page(
        a,
        [(0, j * 20, 100, 14) for j in range(6)]
        + [(120, j * 20, 100, 14) for j in range(2)],
        name="eight",
    )
    counts = a.clear_rect_counts()
    assert counts == [8, 1]  # 8 == cap: passes
    out = a.write_spec(tmp_path / "doc.json")
    assert out and (tmp_path / "doc.json").exists()


def test_nine_uncovered_rects_rejected_at_build_doc_and_write_spec(tmp_path):
    _require_rung024()
    a = Author(255, 200)
    # the 9-widget page FIRST: page "nine"'s own count is 1 (only
    # "far"'s rect is uncovered by it), but the count measured for
    # page "far" is 9 — none of its rect covers any of "nine"'s rects
    # -> the gate trips naming page "far" with 9 > 8
    _rects_page(
        a,
        [(0, j * 20, 100, 14) for j in range(6)]
        + [(120, j * 20, 100, 14) for j in range(3)],
        name="nine",
    )
    _rects_page(a, [(0, 150, 40, 20)], name="far")
    assert a.clear_rect_counts() == [1, 9]

    with pytest.raises(fx.AuthorClearRectError) as exc:
        a.build_doc()
    msg = str(exc.value)
    assert "far" in msg           # names the offending page (count 9)
    assert "page 1" in msg        # its page index
    assert "9" in msg             # measured count
    assert "8" in msg             # the cap MAX_CLR

    with pytest.raises(fx.AuthorClearRectError):
        a.write_spec(tmp_path / "doc.json")
    assert not (tmp_path / "doc.json").exists()
