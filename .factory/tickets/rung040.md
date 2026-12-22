# rung040 — Arc 3 / R040: end-to-end GUI <-> AI round-trip integration test (shell edits -> spec -> .rts.png; blueprint -> Author -> spec -> .rts.png)

## Provenance (Brake #3)

- Charter: `docs/CHARTER.md` Arc 3 / Rung R040 ("End-to-end GUI <-> AI
  round-trip integration test (edit in shell -> blueprint -> Author ->
  pixel_page_spec -> .rts.png --verify and --census separate passes)").
- Adaptation note (measured ground truth): NO Document->blueprint
  decompiler exists — the charter R036 number was consumed by rts-harness
  Stage 1 (queue_state.json is authoritative; commit 15a08c6). The two
  LANDED entry points that converge on .rts.png are chained instead:
  shell leg (dispatch edits -> export_pixel_page_spec) and AI leg
  (blueprint JSON -> from_blueprint -> write_spec). "Blue-
  print -> Author -> pixel_page_spec" is honored verbatim on the AI leg.
- Landed prior art: rung027 (blueprint loader, `.factory/receipts/rung027.md`),
  rung030 (differential fuzzer conventions, `.factory/receipts/rung030_RECEIPT.md`),
  rung038/039 locked contracts.

## Read first

- `docs/CHARTER.md` (Arc 3 section)
- `docs/AUTHOR_SDK_SPEC.md`, `docs/AGENT_CONTRACT.md`
- `.factory/receipts/rung038.md`, `.factory/receipts/rung039.md`
  (locked bridge + budget contracts this test consumes verbatim)
- `.factory/receipts/rung027.md` (from_blueprint gates)
- `tests/test_e2e_golden.py`, `tests/test_bridge.py` (existing e2e style)

## Existing Tech & Prior Art

`flashx_shell` bridge dispatch (headless edit commands), `flashx_ir`
export_pixel_page + compile_rts, `flashx_author_blueprint.from_blueprint`,
`flashx_author` gate stack + budget_from_spec, `flashx_author_preview`
render_spec_ascii, `pixel_page_compile.py --verify/--census` (read-only).

## Scope

ALLOWED:
- `tests/test_e2e_rung040.py` (new integration test module only; small
  fixture helpers inside it).
- Any bug fixes this e2e surfaces must be filed as findings in the
  receipt — fixes to EXISTING modules are out of scope except one-line
  repairs in the NEW test module itself.

MUST-NOT-TOUCH (explicit exclusions): pixel_page_compile.py (read-only); new product modules (this
rung is a test-only rung); golden fixture changes; `.factory/` mutations
by the builder; clean-room law binding.

## Laws & Contracts (hard) — interfaces LOCKED (scope guards) — interfaces LOCKED (scope guards: Arc 3 batch rung038/039/040)

Interface signatures frozen BEFORE any builder starts; this rung consumes
rung038/039 contracts verbatim. (Shared block — identical text in
rung038/039/040 tickets.)

1. `flashx_author.budget_from_spec(spec: dict) -> dict` (rung038 adds it;
   rung039/040 consume it): same dict shape as Author.budget(); derived
   from the SAME gate helpers (pool formula, api: endpoint rule,
   clear-rect formula) via shared module-level helpers; reports, never
   raises, on over-cap input; additive only.
2. flashx_shell bridge commands (rung038 adds "budget"; rung039 adds
   "export_rts"/"preview_ascii"; rung040 consumes all three):
   - "budget" args {} -> {"budget": <budget_from_spec dict>}.
   - "export_rts" args {"path": str} -> export_pixel_page_spec(doc) ->
     tempfile spec -> `--verify` (rc gate) -> `--census` SEPARATE
     invocation -> compile_rts -> artifacts at "path" only on success;
     fail closed otherwise ({"ok": false, "error": <msg>}, no files).
   - "preview_ascii" args {} -> {"ascii": render_spec_ascii(spec)}.
   - Headless-testable through decode_and_dispatch (no WebKit needed).
3. Lane laws (every rung in this batch):
   - RED-LEG IDIOM (lane rule [10]): branch repro tests on
     `importlib.util.find_spec(...)` so unpatched HEAD exits pytest rc=1,
     never rc=2.
   - `--verify` and `--census` are ALWAYS separate compiler invocations
     whenever pixel_page_compile.py runs.
   - OS temp/scratch only via
     `tempfile.TemporaryDirectory(prefix="flashx_fuzz_")`; never commit
     fuzz/compile artifacts or `.hypothesis/`.
   - Existing golden fixtures byte-stable; clean-room law binding; the
     builder never mutates `.factory/`.
   - Never weaken a gate: any threshold change voids this ticket.

## Acceptance Gates (RED-first)

Gate command:
`cd /home/jericho/projects/zion/projects/flashx && PYTHONPATH=src /home/jericho/.local/bin/pytest -q tests/test_e2e_rung040.py`

Falsifiable criteria:
1. Shell leg: a scripted dispatch sequence (draw shapes, add a tab with
   `page:` action, add a button with an `api:` action, edit labels) on a
   fresh Document, then bridge "export_rts" to a tmp path -> ok:true and
   a non-empty deterministic .rts.png.
2. AI leg: the SAME visual layout expressed as blueprint JSON ->
   from_blueprint -> write_spec -> the same separate --verify/--census
   passes -> non-empty .rts.png.
3. Cross-leg invariant: both legs' budget_from_spec dicts agree on
   widgets.used, actions.used and api_endpoints.used (the two authoring
   surfaces describe the same capacity).
4. Negative: a poisoned variant of the AI-leg blueprint that exceeds
   POOL_CAP fails closed at the correct gate with rc=1 evidence and
   produces no .rts.png.

RED failure evidence: on unpatched HEAD (rung038/039 not yet landed when
this test is authored first) the repro branches on
`importlib.util.find_spec` and asserts False — pytest rc=1; rc=2 is
REFUSED. If rung038/039 are already LANDED, the RED leg is the failing
cross-leg assertions themselves (run and show rc=1 before writing the
green assertions).

## Definition of done

- All gates GREEN; receipt at `.factory/receipts/rung040.md`.
- "What PASS does NOT prove" fence (e.g., PASS does not prove the GUI is
  visually correct in WebKit (headless dispatch only); PASS does not
  prove the .rts.png apps behave correctly inside Geometry OS at
  runtime; PASS does not prove every possible edit sequence round-trips
  — only the scripted fixture).
- Never-weaken-guard clause; existing suites still pass.
- Commit per sub-step; commit scope enumerates exact paths.
- Deliberately not added: an IR->blueprint decompiler (would be a new
  product module — unchartered here; the two-leg convergence replaces
  it); property-based fuzzing of edit sequences (rung030 owns fuzzing
  methodology; this rung is a fixed deterministic e2e chain).
