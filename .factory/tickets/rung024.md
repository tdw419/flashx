# rung024 — MAX_CLR=8 cross-page damage-clear gate (100% compiler-crash parity)

Grounded in the Tier 3 compile receipt (docs/TIER3_COMPILE_RECEIPT.md)
and verified against pixel_page_compile.py:297-309. After rung023
(doc-total 32 widgets, POOL_CAP=1024, WIN_H=200), MAX_CLR=8 is the
LAST compiler `SystemExit` not yet gated at author time:

    def subset(r, s):
        return (r["x"] >= s["x"] and r["y"] >= s["y"]
                and r["x"] + r["w"] <= s["x"] + s["w"]
                and r["y"] + r["h"] <= s["y"] + s["h"])

    for pi in range(len(pages)):
        mine = [r for r in records if r["page"] == pi]
        others = [r for r in records if r["page"] != pi]
        clr = [r for r in others if not any(subset(r, s) for s in mine)]
        if len(clr) > MAX_CLR:
            raise SystemExit(f"page {pi}: too many clear rects {len(clr)} > {MAX_CLR}")

A 3-page app with 5 non-overlapping distinct widget rects per page
(only 15 total widgets) currently passes check() and crashes the
compiler with `10 > 8`. This rung closes that final parity gap.

## Deliverable (src/flashx_author.py, additive)

1. Export `MAX_CLR = 8` and `AuthorClearRectError(AuthorGeometryError)`
   in `src/flashx_author.py` (`__all__`).
2. Add `Author.clear_rect_counts() -> List[int]`: pure deterministic
   computation mirroring the exact `subset(r, s)` rule above over all
   pages (`len(pages)` entries, one integer count per page).
   Single-page documents return `[0]`; identical-footprint multi-page
   documents (like rung019's 3 pages) return `[0, 0, 0]`.
3. Enforce the `MAX_CLR = 8` gate inside `Author._run_gates()` (called
   by `build_doc()` and `write_spec()`): if any page's clear-rect count
   exceeds `MAX_CLR`, raise `AuthorClearRectError` naming the page,
   the measured count, and `MAX_CLR` (8).

## Laws (hard)

- Mirror the compiler's exact subset semantics (do NOT deduplicate or
  merge rects; count every rect `r` in `others` not contained in any
  rect `s` in `mine`, matching pixel_page_compile.py:297-309).
- All existing gates unchanged; rung019 golden fixture stays
  byte-stable (`clear_rect_counts() == [0, 0, 0]`).
- Clean-room; no .factory edits; public model APIs only (rung007).
- RED-LEG IDIOM: branch the repro on `hasattr(flashx_author, "MAX_CLR")`
  so the unpatched tree fails with pytest rc=1 (assertion failure),
  never rc=2 (collection error).

## Tests (RED first, skip-free, hermetic)

- Single-page doc returns `clear_rect_counts() == [0]`.
- Multi-page doc with identical footprints (e.g. 3 pages sharing the
  same widget rects) returns `[0, 0, 0]` and passes `write_spec()`.
- Subset coverage proof: a larger rect on page B covering a smaller
  rect on page A counts as 0 clear rects for page B (boundary equality
  `r.x == s.x` and `r.x+r.w == s.x+s.w` counts as covered).
- Exact boundary: 8 uncovered rects from other pages PASSES; 9
  uncovered rects REJECTS at `build_doc()`/`write_spec()` with
  `AuthorClearRectError` naming the page, count (9), and cap (8).
- Existing regression suite and golden masters remain green and
  byte-stable.
