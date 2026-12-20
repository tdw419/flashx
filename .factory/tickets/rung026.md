# rung026 — `grid()` layout helper + `Author.budget()` & `check --budget`

Grounded in the rung020 flow helpers (`row`, `column`, `footer_band`)
and the rung023/rung024 compiler-parity caps. Adds deterministic 2D
grid placement and live capacity reporting so authors and AI agents can
see exact headroom before hitting any cap.

## Deliverable (src/flashx_author.py, additive)

1. **`grid(cols, rows, cell_w, cell_h, x, y, gap_x=0, gap_y=0) -> List[Tuple[int, int, int, int]]`**
   (exported in `__all__`):
   - Pure deterministic arithmetic returning `cols * rows` rects in
     row-major order: for `r` in `range(rows)`, for `c` in `range(cols)`:
     `(x + c * (cell_w + gap_x), y + r * (cell_h + gap_y), cell_w, cell_h)`.
   - Validates `cols, rows, cell_w, cell_h` are positive ints (not bool),
     `gap_x, gap_y` are non-negative ints (not bool), and `x, y` are
     ints (not bool); raises `AuthorError` on invalid arguments.
   - As with `row()`/`column()`, `widget()` gates remain the referee.
2. **`Author.budget() -> dict`**: returns live usage and caps across
   every compiler limit:
   ```python
   {
       "pages": len(self.pages),
       "widgets": {"used": total_widgets, "max": MAX_WIDGETS},
       "actions": {"used": len(self._actions), "max": MAX_ACTIONS},
       "api_endpoints": {"used": len(self._api_endpoints), "max": MAX_API_ENDPOINTS},
       "pool_bytes": {"used": pool_bytes, "max": POOL_CAP},
       "clear_rects_per_page": self.clear_rect_counts(),
       "max_clear_rects": MAX_CLR,
   }
   ```
   `pool_bytes` MUST use the exact same helper as the rung023 `POOL_CAP`
   gate (no text dedup, `api:` stripped and deduped).
3. **`--budget` optional flag on `python3 -m flashx_author check <script> [--budget]`**:
   - When `--budget` is NOT passed, `check` output is 100% unchanged
     (single line `OK <pages>/<widgets>` or `FAIL ...`).
   - When `--budget` IS passed and the check succeeds, prints a second
     line containing deterministic JSON of `author.budget()`
     (`json.dumps(budget, sort_keys=True)`).

## Laws (hard)

- Additive only; all existing gates, CLI defaults, and golden fixtures
  remain untouched and byte-stable.
- Clean-room; no .factory edits; public model APIs only (rung007).
- RED-LEG IDIOM: branch the repro on `hasattr(flashx_author, "grid")`
  and `hasattr(Author, "budget")` so unpatched HEAD fails with pytest
  rc=1, never rc=2.

## Tests (RED first, skip-free, hermetic)

- `grid(2, 3, 50, 20, 8, 30, gap_x=4, gap_y=6)` produces 6 disjoint
  rects in exact row-major coordinates; feeding them into `widget()`
  passes all gates (`Author(255, 200)`).
- `grid()` rejects `cols=0`, `rows=-1`, `cell_w=0`, `gap_x=-1`, and
  booleans with `AuthorError`.
- `Author.budget()` reports exact `widgets`, `actions`, `api_endpoints`,
  `pool_bytes`, and `clear_rects_per_page` on a multi-page colored doc
  and matches the compiler's exact byte count.
- `python3 -m flashx_author check <script> --budget` exits 0 and emits
  the `OK` line followed by valid JSON matching `Author.budget()`;
  omitting `--budget` emits only the single `OK` line.
