# rung041 — Arc 4 / R041: examples/file_browser (.rts.png read-only directory/file inspector tile)

## Provenance (Brake #3)

- Charter: `docs/CHARTER.md` Arc 4 / Rung R041 ("examples/file_browser
  (.rts.png read-only directory/file inspector tile within 32-widget,
  1024 B pool, clr_counts=0 envelope)"). NOTE: 32 is the PER-PAGE cap;
  the rung034 doc-total cap is 60 — the envelope below states both.
- Landed prior art: rung028 (examples/ showcase apps + verification
  suite, `.factory/receipts/rung028.md`), rung026 (budget(),
  `.factory/receipts/rung026.md`), rung029 (ASCII previewer,
  `.factory/receipts/rung029.md`).

## Read first

- `docs/CHARTER.md` (Arc 4 section), `docs/AUTHOR_SDK_SPEC.md`
- `.factory/receipts/rung028.md` (example-app conventions + verification suite)
- `examples/system_monitor.py`, `examples/glyph_studio.py` (era-safe
  palette law, dock/strip geometry, budget header comments)
- `src/flashx_author.py` (gates, budget()), `src/flashx_author_preview.py`

## Existing Tech & Prior Art

`flashx_author` (Author, page/widget/nav_bar/grid helpers, gates,
budget()), `flashx_author_preview` (render_spec_ascii),
`flashx_author_blueprint` (JSON parity option), tests/test_examples_apps.py
(existing example-suite harness pattern).

## Scope

ALLOWED:
- `examples/file_browser.py` (new catalog app; read-only inspector tile:
  directory/file listing rows within the pixel-page safe frame, nav
  widgets for up/into, no write actions).
- `examples/file_browser_blueprint.json` (optional JSON parity twin, as
  rung028 did).
- `tests/test_examples_rung041.py`.
- Compile/verify/census artifacts ONLY inside
  `tempfile.TemporaryDirectory(prefix="flashx_fuzz_")` at test time.

MUST-NOT-TOUCH (explicit exclusions): any filesystem WRITE surface or shell-out (the app is a
read-only TILE — it ships static/deterministic placeholder entries in
the fixture, it does not read the live filesystem at compile time);
changes to flashx_author/flashx_ir/flashx_shell; golden fixtures;
`.factory/` mutations by the builder; clean-room law binding.

## Laws & Contracts (hard) — interfaces LOCKED (scope guards)

- Envelope (measured, from rung023/024/034 parity work): per-page
  widgets <= 32, doc-total widgets <= 60, pool bytes <= 1024 (POOL_CAP),
  clr_counts == 0 (charter R041 demands zero cross-page damage-clear
  rects), api endpoints <= 8.
- Separate `--verify` and `--census` compiler invocations, never chained.
- RED-LEG IDIOM (lane rule [10]): branch repro tests on
  `importlib.util.find_spec(...)` so unpatched HEAD exits pytest rc=1,
  never rc=2.
- Era-safe palette law (rung009): color ranges, never brand hex.
- Existing golden fixtures byte-stable; builder never mutates
  `.factory/`; never weaken a gate.

## Acceptance Gates (RED-first)

Gate command:
`cd /home/jericho/projects/zion/projects/flashx && PYTHONPATH=src /home/jericho/.local/bin/pytest -q tests/test_examples_rung041.py`

Falsifiable criteria:
1. Gate stack: `PYTHONPATH=src python3 -m flashx_author check
   examples/file_browser.py --json` exits 0; the built Author's
   budget() shows widgets used <= 60, pool_bytes used <= 1024, every
   clear_rects_per_page == 0 (exact-zero assert, not <=).
2. Separate compile passes: `pixel_page_compile.py --verify` rc=0 AND a
   SEPARATE `--census` run rc=0 on the emitted spec (scratch tempdir
   only); a second run reproduces byte-identical .rts.png (determinism).
3. Deterministic ASCII: render_spec_ascii output is byte-stable across
   two invocations and contains the app's title row.
4. (If JSON twin shipped) from_blueprint(file_browser_blueprint.json)
   produces a budget dict equal to the Python-authored app's budget.

RED failure evidence: on unpatched HEAD the repro branches on
`importlib.util.find_spec("examples.file_browser")` (module absent) and
asserts False — pytest rc=1; rc=2 is REFUSED.

## Definition of done

- All gates GREEN; receipt at `.factory/receipts/rung041.md` including
  the separate --verify/--census compile proof (scratch paths).
- "What PASS does NOT prove" fence (e.g., PASS does not prove the tile
  mounts inside Geometry OS or that runtime clicks resolve — compile-time
  gates + budget + preview only; PASS does not prove live directory
  reading (deliberately static fixture content)).
- Never-weaken-guard clause; existing suites still pass.
- Commit per sub-step; commit scope enumerates exact paths.
- Deliberately not added: live filesystem traversal at runtime or in
  tests (read-only TILE ships deterministic fixture entries); scrolling
  (pixel-page widgets have no scroll primitive — paging via nav buttons
  only if envelope allows).
