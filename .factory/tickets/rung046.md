# rung046 — Arc 4 / R046: examples/palette_studio (.rts.png 24-bit RGB swatch & contrast previewer exercising RGB emitter forwarding)

## Provenance (Brake #3)

- Charter: `docs/CHARTER.md` Arc 4 / Rung R046 ("examples/palette_studio
  (.rts.png 24-bit RGB swatch & contrast previewer exercising RGB emitter
  forwarding)").
- Landed prior art: rung041/042 (catalog app conventions,
  `.factory/receipts/rung041.md`, `.factory/receipts/rung042.md`), rung023
  (compiler-cap parity of color/assembler resolution,
  `.factory/receipts/rung023.md`), rung009 (era-safe palette law).

## Read first

- `docs/CHARTER.md` (Arc 4 section), `docs/AUTHOR_SDK_SPEC.md`
- `.factory/receipts/rung041.md`, `.factory/receipts/rung042.md`
- `.factory/receipts/rung023.md` (color resolution parity)
- `examples/file_browser.py`, `examples/system_monitor.py`
- `src/flashx_author.py` (gates, budget(), color forwarding),
  `src/flashx_author_preview.py`, `src/pixel_page_compile.py` (RGB emitter)

## Existing Tech & Prior Art

`flashx_author` (Author, pages, actions, nav_bar/grid helpers, gates,
budget(), color handling), `flashx_author_preview` (render_spec_ascii),
`tests/test_examples_apps.py` suite pattern, rung041/042 test patterns.

## Scope

ALLOWED:
- `examples/palette_studio.py` (swatch page: a deterministic grid of RGB
  swatch widgets whose authored colors exercise the RGB color forwarding
  path through flashx_author gates; contrast-preview page: paired
  foreground/background swatches from the same fixture palette).
- `examples/palette_studio_blueprint.json` (optional JSON parity twin).
- `tests/test_examples_rung046.py`.
- Compile/verify/census artifacts ONLY inside
  `tempfile.TemporaryDirectory(prefix="flashx_fuzz_")` at test time.

MUST-NOT-TOUCH (explicit exclusions): no interactive color editing or
pickers (read-only previewer); changes to flashx_author / flashx_ir /
flashx_shell / pixel_page_compile.py color handling; golden fixtures;
`.factory/` mutations by the builder; clean-room law binding.

## Laws & Contracts (hard) — interfaces LOCKED (scope guards)

- Envelope (measured, rung023/024/034): per-page widgets <= 32, doc-total
  <= 60, pool bytes <= 1024, clear_rects_per_page <= 8 (MAX_CLR) — target
  clr_counts == 0; any page > MAX_CLR is a gate failure.
- RGB forwarding law: every swatch color is an authored [r,g,b] triple
  that must survive unchanged into the compiled spec (forwarding, not
  re-mapping); the gate asserts authored vs compiled color equality per
  swatch. Era-safe palette law (rung009) still applies to UI chrome
  (chrome colors as ranges, never brand hex); the swatch fixture itself
  is the palette under test.
- Separate `--verify` and `--census` compiler invocations, never chained.
- RED-LEG IDIOM (lane rule [10]): branch repro tests on
  `importlib.util.find_spec(...)` so unpatched HEAD exits pytest rc=1,
  never rc=2.
- Existing golden fixtures byte-stable; builder never mutates
  `.factory/`; never weaken a gate.

## Acceptance Gates (RED-first)

Gate command:
`cd /home/jericho/projects/zion/projects/flashx && PYTHONPATH=src /home/jericho/.local/bin/pytest -q tests/test_examples_rung046.py`

Falsifiable criteria:
1. Gate stack: `PYTHONPATH=src python3 -m flashx_author check
   examples/palette_studio.py --json` exits 0; budget() shows doc-total
   widgets <= 60, pool_bytes <= 1024, every clear_rects_per_page <= 8.
2. RGB forwarding: for every swatch widget in the compiled spec, the
   compiled color equals the authored [r,g,b] fixture value (assert per
   swatch; any mismatch fails the gate).
3. Separate compile passes: `pixel_page_compile.py --verify` rc=0 AND a
   SEPARATE `--census` run rc=0 (scratch tempdir only); byte-identical
   .rts.png across two runs.
4. Deterministic ASCII: render_spec_ascii byte-stable across two runs and
   contains the swatch grid title row; contrast page reachable via its
   `page:` action (assert the page-name set is exactly {swatches,
   contrast}).
5. (If JSON twin shipped) from_blueprint(palette_studio_blueprint.json)
   budget dict equals the Python-authored app's budget dict.

RED failure evidence: on unpatched HEAD the repro branches on
`importlib.util.find_spec("examples.palette_studio")` (module absent)
and asserts False — pytest rc=1; rc=2 is REFUSED.

## Definition of done

- All gates GREEN; receipt at `.factory/receipts/rung046.md` including
  the separate --verify/--census compile proof (scratch paths).
- "What PASS does NOT prove" fence (e.g., PASS does not prove the studio
  mounts inside Geometry OS or that colors render with display-level
  fidelity (compile-time gates + budget + preview only); PASS does not
  prove WCAG conformance of any contrast pair — the preview is
  presentational).
- Never-weaken-guard clause; existing suites still pass.
- Commit per sub-step; commit scope enumerates exact paths.
- Deliberately not added: interactive color pickers/editing, HSL/HSV
  conversion, palette import/export formats, WCAG scoring.
