# rung042 — Arc 4 / R042: examples/process_monitor (.rts.png tabbed CPU/tile/box monitor aligning with SYSMON_FX wire envelope)

## Provenance (Brake #3)

- Charter: `docs/CHARTER.md` Arc 4 / Rung R042 ("examples/process_monitor
  (.rts.png tabbed CPU/tile/box monitor aligning with SYSMON_FX wire
  envelope)").
- Landed prior art: rung028 (`examples/system_monitor.py` is the direct
  predecessor — `.factory/receipts/rung028.md`), rung035
  (app_slot nesting + clear-rect naming, `.factory/receipts/rung035.md`),
  rung026 (budget(), `.factory/receipts/rung026.md`).

## Read first

- `docs/CHARTER.md` (Arc 4 section), `docs/AUTHOR_SDK_SPEC.md`
- `.factory/receipts/rung028.md` (system_monitor conventions)
- `.factory/receipts/rung035.md` (MAX_CLR naming + app_slot contract)
- `examples/system_monitor.py`, `examples/zone_manager.py`
- `src/flashx_author.py` (gates, budget()), `src/flashx_author_preview.py`

## Existing Tech & Prior Art

`flashx_author` (Author, tab widgets with page: actions, nav_bar/grid
helpers, gates, budget()), `flashx_author_preview`
(render_spec_ascii), tests/test_examples_apps.py suite pattern.

## Scope

ALLOWED:
- `examples/process_monitor.py` (tabbed monitor: one page per tab — CPU,
  tile, box — using page: tab actions; static deterministic sample
  metrics in the fixture).
- `examples/process_monitor_blueprint.json` (optional JSON parity twin).
- `tests/test_examples_rung042.py`.
- Compile/verify/census artifacts ONLY inside
  `tempfile.TemporaryDirectory(prefix="flashx_fuzz_")` at test time.

MUST-NOT-TOUCH (explicit exclusions): live process/system sampling at compile time or runtime (the
tile ships deterministic sample values); changes to
flashx_author/flashx_ir/flashx_shell; app_slot nesting (rung447 contract
is geometry_os scope — static tabs only here); golden fixtures;
`.factory/` mutations by the builder; clean-room law binding.

## Laws & Contracts (hard) — interfaces LOCKED (scope guards)

- Envelope (measured, rung023/024/034): per-page widgets <= 32, doc-total
  <= 60, pool bytes <= 1024, clear_rects_per_page <= 8 (MAX_CLR) — and
  the CPU/tile/box tab pages SHOULD share a common dock/strip geometry
  (as glyph_studio's shared dock footprint does) to keep clear rects at
  or near 0; any page > MAX_CLR is a gate failure.
- Distinct first-tab targets per page (Author page() gate), tab actions
  `page:<t>` naming each tab page deterministically.
- Separate `--verify` and `--census` compiler invocations, never chained.
- RED-LEG IDIOM (lane rule [10]): branch repro tests on
  `importlib.util.find_spec(...)` so unpatched HEAD exits pytest rc=1,
  never rc=2.
- Era-safe palette law (rung009): color ranges, never brand hex.
- Existing golden fixtures byte-stable; builder never mutates
  `.factory/`; never weaken a gate.

## Acceptance Gates (RED-first)

Gate command:
`cd /home/jericho/projects/zion/projects/flashx && PYTHONPATH=src /home/jericho/.local/bin/pytest -q tests/test_examples_rung042.py`

Falsifiable criteria:
1. Gate stack: `PYTHONPATH=src python3 -m flashx_author check
   examples/process_monitor.py --json` exits 0; budget() shows doc-total
   widgets <= 60, pool_bytes <= 1024, every clear_rects_per_page <= 8;
   each tab page reachable via its `page:` action name (assert the
   page-name set is exactly {cpu, tile, box} tab targets).
2. Separate compile passes: `pixel_page_compile.py --verify` rc=0 AND a
   SEPARATE `--census` run rc=0 (scratch tempdir only); byte-identical
   .rts.png across two runs.
3. Deterministic ASCII: render_spec_ascii byte-stable across two runs
   and contains each tab page's title row.
4. (If JSON twin shipped) from_blueprint(process_monitor_blueprint.json)
   budget dict equals the Python-authored app's budget dict.

RED failure evidence: on unpatched HEAD the repro branches on
`importlib.util.find_spec("examples.process_monitor")` (module absent)
and asserts False — pytest rc=1; rc=2 is REFUSED.

## Definition of done

- All gates GREEN; receipt at `.factory/receipts/rung042.md` including
  the separate --verify/--census compile proof (scratch paths).
- "What PASS does NOT prove" fence (e.g., PASS does not prove the monitor
  mounts inside Geometry OS or that tab clicks resolve at runtime
  (compile-time gates + budget + preview only); PASS does not prove live
  CPU/box telemetry (deterministic fixtures by design)).
- Never-weaken-guard clause; existing suites still pass.
- Commit per sub-step; commit scope enumerates exact paths.
- Deliberately not added: live telemetry sampling, app_slot nesting of
  child VMs (rung447/geometry_os scope), scrolling primitives.
