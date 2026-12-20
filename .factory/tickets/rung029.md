# rung029 — Deterministic ASCII visual layout previewer (`src/flashx_author_preview.py`)

Gives both humans and AI agents an instant, deterministic terminal
preview of every page's `(256, 200)` widget layout *before* compiling
or booting a `.rts.png`. Makes spatial overlaps, crowding, off-balance
margins, and tab slot positions immediately visible in plain text.

## Deliverable (`src/flashx_author_preview.py`, stdlib only)

1. **Public API (`__all__`)**:
   - `TYPE_BADGE = {"tab": "T", "button": "B", "header": "H", "card": "C", "text": "t"}`
   - `render_page_ascii(page: dict, cols: int = 64, rows: int = 25, win_w: int = 256, win_h: int = 200) -> str`:
     - Validates `cols >= 16`, `rows >= 8`, `win_w > 0`, `win_h > 0`
       (raises `ValueError` on invalid dimensions).
     - Maps each widget's `(x, y, w, h)` from `(win_w, win_h)` into a
       `cols x rows` ASCII character grid with `+`, `-`, `|` borders
       (or minimal bounded label if a box maps to < 3 rows/cols) and
       places `[<badge>] <text>` truncated cleanly inside the box.
     - Prefixes a deterministic header line:
       `=== page: <name> (<n> widgets) ===`
       and wraps the canvas in an outer border (`cols + 2` wide) so
       canvas edges and `footer_band` alignment are unmistakable.
     - Pure ASCII, no ANSI color codes, trailing newline, 100%
       deterministic.
   - `render_spec_ascii(source, cols: int = 64, rows: int = 25) -> str`:
     - Accepts either a `flashx_author.Author` (runs `build_doc()` and
       exports its spec) OR an already-emitted pixel_page spec `dict`.
     - Renders all pages separated by a blank line.
   - `main(argv=None) -> int`: CLI for
     `python3 -m flashx_author_preview <script.py|blueprint.json|spec.json> [--cols 64] [--rows 25]`:
     - `.py`: loads via `flashx_author` `build()` (gated!), renders.
     - `.json`: if it contains `"pages"` where pages have `"widgets"`
       with `"skipped"` (emitted spec), renders directly; otherwise
       loads via `flashx_author_blueprint.load_blueprint()`.
     - Exits 0 on success, 1 with a clear `FAIL ...` error on failure.

## Laws (hard)

- Read-only visualizer: never mutates the Author/Document or bypasses
  any `flashx_author` gate when previewing an `Author`, `.py` script,
  or blueprint JSON.
- Pure stdlib Python; zero terminal/ANSI dependencies; deterministic
  ASCII output.
- Clean-room; no .factory edits; existing goldens untouched.
- RED-LEG IDIOM (lane rule [10]): branch the repro on
  `importlib.util.find_spec("flashx_author_preview") is not None`
  with an explicit `assert False` RED leg when absent (pytest rc=1,
  never rc=2).

## Tests (RED first, skip-free, hermetic)

- Renders `examples/zone_manager.py` (via `Author`) and
  `tests/_fixtures/rung019_zone_manager_golden.json` (via spec dict):
  output is pure ASCII, deterministic across calls, contains all 3
  page headers (`=== page: status`, `=== page: zones`, `=== page: log`),
  and visibly contains key widget labels (`STATUS`, `ZONES`, `LOG`,
  `PANEL A`, `PANEL B`).
- Distinct-input gate: moving a widget horizontally/vertically changes
  the rendered ASCII grid (not a constant stub).
- Invalid `cols`/`rows` rejected with `ValueError`.
- CLI exits 0 on `examples/zone_manager.py`,
  `examples/zone_manager_blueprint.json`, and
  `tests/_fixtures/rung019_zone_manager_golden.json`, and exits 1 on a
  gate-failing script.
