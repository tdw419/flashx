# rung043 — Arc 4 / R043: examples/glyph_inspector (.rts.png widget-table & Hilbert manifest inspector precursor for self-editing)

## Provenance (Brake #3)

- Charter: `docs/CHARTER.md` Arc 4 / Rung R043 ("examples/glyph_inspector
  (.rts.png widget-table & Hilbert manifest inspector precursor for
  self-editing)").
- Landed prior art: rung041 (`examples/file_browser.py` read-only inspector
  conventions, `.factory/receipts/rung041.md`), rung042 (tabbed monitor with
  `page:` actions, `.factory/receipts/rung042.md`), rung028
  (`examples/system_monitor.py` conventions, `.factory/receipts/rung028.md`).

## Read first

- `docs/CHARTER.md` (Arc 4 section), `docs/AUTHOR_SDK_SPEC.md`
- `.factory/receipts/rung041.md` (file_browser read-only tile conventions)
- `.factory/receipts/rung042.md` (tabbed page: action conventions)
- `examples/file_browser.py`, `examples/process_monitor.py`
- `src/flashx_author.py` (gates, budget()), `src/flashx_author_preview.py`

## Existing Tech & Prior Art

`flashx_author` (Author, pages, actions, nav_bar/grid helpers, gates,
budget()), `flashx_author_preview` (render_spec_ascii),
`tests/test_examples_apps.py` suite pattern, rung041/042 test patterns.

## Scope

ALLOWED:
- `examples/glyph_inspector.py` (read-only inspector tile: a static,
  deterministic sample widget-table / Hilbert manifest rendered as rows —
  columns such as widget id, type, rect, color, page, and a presentational
  Hilbert order label sourced from the fixture; precursor for self-editing,
  strictly read-only here).
- `examples/glyph_inspector_blueprint.json` (optional JSON parity twin).
- `tests/test_examples_rung043.py`.
- Compile/verify/census artifacts ONLY inside
  `tempfile.TemporaryDirectory(prefix="flashx_fuzz_")` at test time.

MUST-NOT-TOUCH (explicit exclusions): no self-editing or write actions
(read-only precursor only); no live reads of Geometry OS manifests or this
repo's `.factory/` state at compile time or runtime (the tile ships a
deterministic sample manifest fixture); changes to flashx_author /
flashx_ir / flashx_shell / flashx_author_preview; golden fixtures;
`.factory/` mutations by the builder; clean-room law binding.

## Laws & Contracts (hard) — interfaces LOCKED (scope guards)

- Envelope (measured, rung023/024/034): per-page widgets <= 32, doc-total
  <= 60, pool bytes <= 1024, clear_rects_per_page <= 8 (MAX_CLR) — target
  clr_counts == 0; any page > MAX_CLR is a gate failure.
- The Hilbert column is a presentational fixture label: this rung does NOT
  implement Hilbert curve computation or manifest parsing (Geometry OS
  scope); shipping either is a scope violation.
- Separate `--verify` and `--census` compiler invocations, never chained.
- RED-LEG IDIOM (lane rule [10]): branch repro tests on
  `importlib.util.find_spec(...)` so unpatched HEAD exits pytest rc=1,
  never rc=2.
- Era-safe palette law (rung009): color ranges, never brand hex.
- Existing golden fixtures byte-stable; builder never mutates
  `.factory/`; never weaken a gate.

## Acceptance Gates (RED-first)

Gate command:
`cd /home/jericho/projects/zion/projects/flashx && PYTHONPATH=src /home/jericho/.local/bin/pytest -q tests/test_examples_rung043.py`

Falsifiable criteria:
1. Gate stack: `PYTHONPATH=src python3 -m flashx_author check
   examples/glyph_inspector.py --json` exits 0; budget() shows doc-total
   widgets <= 60, pool_bytes <= 1024, every clear_rects_per_page <= 8;
   the manifest fixture renders >= 1 manifest row widget (assert the row
   count from the fixture equals the widget count in the budget report
   for the manifest page).
2. Separate compile passes: `pixel_page_compile.py --verify` rc=0 AND a
   SEPARATE `--census` run rc=0 (scratch tempdir only); byte-identical
   .rts.png across two runs.
3. Deterministic ASCII: render_spec_ascii byte-stable across two runs and
   contains the inspector page's title row and >= 1 manifest row label
   from the fixture.
4. (If JSON twin shipped) from_blueprint(glyph_inspector_blueprint.json)
   budget dict equals the Python-authored app's budget dict.

RED failure evidence: on unpatched HEAD the repro branches on
`importlib.util.find_spec("examples.glyph_inspector")` (module absent)
and asserts False — pytest rc=1; rc=2 is REFUSED.

## Definition of done

- All gates GREEN; receipt at `.factory/receipts/rung043.md` including
  the separate --verify/--census compile proof (scratch paths).
- "What PASS does NOT prove" fence (e.g., PASS does not prove the inspector
  mounts inside Geometry OS or that Hilbert labels match any real curve
  ordering (fixture-presentational by design); PASS does not prove
  self-editing works — that is explicitly out of scope for this precursor).
- Never-weaken-guard clause; existing suites still pass.
- Commit per sub-step; commit scope enumerates exact paths.
- Deliberately not added: self-editing/write actions, live manifest
  ingestion, Hilbert curve computation, manifest diffing.
