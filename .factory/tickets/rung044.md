# rung044 — Arc 4 / R044: examples/network_status (.rts.png read-only loopback endpoint & interface monitor)

## Provenance (Brake #3)

- Charter: `docs/CHARTER.md` Arc 4 / Rung R044 ("examples/network_status
  (.rts.png read-only loopback endpoint & interface monitor)").
- Landed prior art: rung041 (`examples/file_browser.py` read-only tile
  conventions, `.factory/receipts/rung041.md`), rung042 (tabbed monitor
  with `page:` actions, `.factory/receipts/rung042.md`), rung028
  (`examples/system_monitor.py` monitor conventions,
  `.factory/receipts/rung028.md`).

## Read first

- `docs/CHARTER.md` (Arc 4 section), `docs/AUTHOR_SDK_SPEC.md`
- `.factory/receipts/rung041.md`, `.factory/receipts/rung042.md`
- `examples/system_monitor.py`, `examples/file_browser.py`
- `src/flashx_author.py` (gates, budget()), `src/flashx_author_preview.py`

## Existing Tech & Prior Art

`flashx_author` (Author, pages, actions, nav_bar/grid helpers, gates,
budget()), `flashx_author_preview` (render_spec_ascii),
`tests/test_examples_apps.py` suite pattern, rung041/042 test patterns.

## Scope

ALLOWED:
- `examples/network_status.py` (read-only monitor tile: static,
  deterministic sample interface rows (e.g., loopback + fixture interface
  labels with state/address columns) and a loopback endpoint section;
  NO sockets, probes, or I/O of any kind).
- `examples/network_status_blueprint.json` (optional JSON parity twin).
- `tests/test_examples_rung044.py`.
- Compile/verify/census artifacts ONLY inside
  `tempfile.TemporaryDirectory(prefix="flashx_fuzz_")` at test time.

MUST-NOT-TOUCH (explicit exclusions): no socket, subprocess, or network
operations at compile time or runtime (the verifier is net-isolated; the
tile ships deterministic sample values); changes to flashx_author /
flashx_ir / flashx_shell; golden fixtures; `.factory/` mutations by the
builder; clean-room law binding.

## Laws & Contracts (hard) — interfaces LOCKED (scope guards)

- Envelope (measured, rung023/024/034): per-page widgets <= 32, doc-total
  <= 60, pool bytes <= 1024, clear_rects_per_page <= 8 (MAX_CLR) — target
  clr_counts == 0; any page > MAX_CLR is a gate failure.
- Distinct first-tab targets per page (Author page() gate); any tab
  actions `page:<t>` naming each tab page deterministically.
- Separate `--verify` and `--census` compiler invocations, never chained.
- RED-LEG IDIOM (lane rule [10]): branch repro tests on
  `importlib.util.find_spec(...)` so unpatched HEAD exits pytest rc=1,
  never rc=2.
- Era-safe palette law (rung009): color ranges, never brand hex.
- Existing golden fixtures byte-stable; builder never mutates
  `.factory/`; never weaken a gate.

## Acceptance Gates (RED-first)

Gate command:
`cd /home/jericho/projects/zion/projects/flashx && PYTHONPATH=src /home/jericho/.local/bin/pytest -q tests/test_examples_rung044.py`

Falsifiable criteria:
1. Gate stack: `PYTHONPATH=src python3 -m flashx_author check
   examples/network_status.py --json` exits 0; budget() shows doc-total
   widgets <= 60, pool_bytes <= 1024, every clear_rects_per_page <= 8;
   the fixture's interface row count is visible in the compiled widget
   budget (assert expected row count from fixture).
2. Separate compile passes: `pixel_page_compile.py --verify` rc=0 AND a
   SEPARATE `--census` run rc=0 (scratch tempdir only); byte-identical
   .rts.png across two runs.
3. Deterministic ASCII: render_spec_ascii byte-stable across two runs and
   contains the interface-monitor title row and the loopback label from
   the fixture.
4. (If JSON twin shipped) from_blueprint(network_status_blueprint.json)
   budget dict equals the Python-authored app's budget dict.

RED failure evidence: on unpatched HEAD the repro branches on
`importlib.util.find_spec("examples.network_status")` (module absent)
and asserts False — pytest rc=1; rc=2 is REFUSED.

## Definition of done

- All gates GREEN; receipt at `.factory/receipts/rung044.md` including
  the separate --verify/--census compile proof (scratch paths).
- "What PASS does NOT prove" fence (e.g., PASS does not prove the monitor
  mounts inside Geometry OS or that it reflects real interface state
  (deterministic fixtures by design); PASS does not prove any network
  reachability — no network I/O exists in the tile).
- Never-weaken-guard clause; existing suites still pass.
- Commit per sub-step; commit scope enumerates exact paths.
- Deliberately not added: live socket/ping/DNS probes, interface
  enumeration, refresh timers.
