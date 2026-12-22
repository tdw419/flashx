# rung038 — Arc 3 / R038: live budget capacity indicator in flashx_shell chrome (widgets/60, pool/1024 B, clr/8)

## Provenance (Brake #3)

- Charter: `docs/CHARTER.md` Arc 3 / Rung R038 ("Live Author.budget()
  capacity indicator widget in flashx_shell status/properties chrome").
- Landed prior art: rung026 (Author.budget() + capacity report,
  .factory/receipts/rung026.md), rung034 (MAX_WIDGETS_DOC_TOTAL 32 -> 60,
  .factory/receipts/rung034.md — NOTE: the charter line's "widgets/32"
  predates rung034; the indicator shows LIVE values from the budget dict,
  it never hardcodes a cap literal).

## Read first

- `docs/CHARTER.md` (Arc 3 section)
- `docs/AUTHOR_SDK_SPEC.md`
- `.factory/receipts/rung026.md` (budget() dict shape + pool formula)
- `.factory/receipts/rung034.md` (doc-total cap 60)
- `src/flashx_author.py` — `Author.budget()` (~line 1271), gate constants
  MAX_WIDGETS_DOC_TOTAL / POOL_CAP / MAX_CLR / MAX_API_ENDPOINTS
- `src/flashx_ir/export_pixel_page.py` — `export_pixel_page_spec(doc)`
- `src/flashx_shell/bridge.py` — dispatch(doc, command, state) convention

## Existing Tech & Prior Art

`flashx_author` (budget(), gate helpers), `flashx_ir.export_pixel_page`
(spec export from the shell-edited Document), `flashx_shell` bridge
(decode_and_dispatch, encode_reply, headless-testable handlers),
`flashx_author_preview` (not modified here).

## Scope

ALLOWED:
- `src/flashx_author.py`: add public `budget_from_spec(spec: dict) -> dict`
  per the locked contract below; factor shared pool/clear-rect helpers to
  module level so Author.budget() and budget_from_spec() call ONE
  implementation.
- `src/flashx_shell/bridge.py`: add the "budget" command (locked schema
  below).
- `src/flashx_shell/` chrome (app.py / panels.py / properties.py, as
  fits the existing layout): a status/properties capacity indicator
  rendering the live ratios, e.g. `widgets 27/60 · pool 412/1024 B ·
  clr 3/8`, refreshed on the existing re-render loop.
- `tests/test_author_rung038.py`, `tests/test_bridge_rung038.py`.

MUST-NOT-TOUCH (explicit exclusions): pixel_page_compile.py (read-only); flashx_author_preview;
flashx_author_blueprint; any gate threshold change; golden fixtures;
`.factory/` mutations by the builder; clean-room law binding.

## Laws & Contracts (hard) — interfaces LOCKED (scope guards) — interfaces LOCKED (scope guards: Arc 3 batch rung038/039/040)

Interface signatures frozen BEFORE any builder starts; rung039/040
consume them verbatim; no rung may rename or reshape them.

1. `flashx_author.budget_from_spec(spec: dict) -> dict` (rung038 adds it;
   rung039/040 consume it):
   - Input: the dict emitted by
     `flashx_ir.export_pixel_page.export_pixel_page_spec(doc)`
     (shape: {"pages": [{"name", "skipped", "widgets": [...]}],
     "actions": [...]}).
   - Output: EXACTLY the `Author.budget()` dict shape: {"pages": int,
     "widgets": {"used", "max"}, "actions": {"used", "max"},
     "api_endpoints": {"used", "max"}, "pool_bytes": {"used", "max"},
     "clear_rects_per_page": {...}, "max_clear_rects": int}.
   - Derivation: pool_bytes reuses the EXACT rung026 pool formula;
     api_endpoints derived by the same `action.startswith("api:")` rule
     as the gate (flashx_author.py ~602-676); clear_rects_per_page reuses
     the rung024/035 clear-rect formula. Shared helpers live at module
     level and are called by BOTH Author.budget() and budget_from_spec()
     — duplicated literals are a gate failure.
   - budget_from_spec REPORTS capacity; it never raises on over-cap
     input (reporting used > max is correct output).
   - Additive: no change to Author.budget(), Author.write_spec(), or any
     gate threshold (MAX_WIDGETS_DOC_TOTAL=60 per rung034, POOL_CAP=1024,
     MAX_CLR=8, MAX_API_ENDPOINTS=8).
2. flashx_shell bridge command (rung038 adds it; rung039/040 consume it):
   - "budget" args {} -> reply {"budget": <budget_from_spec dict>} —
     computed as budget_from_spec(export_pixel_page_spec(doc)) on the
     live edited Document.
   - Handler `_h_budget(doc, args, state)` registered in the bridge
     dispatch table; reply via encode_reply; headless-testable through
     decode_and_dispatch like every existing command (no WebKit needed).
3. Lane laws (every rung in this batch):
   - RED-LEG IDIOM (lane rule [10]): branch repro tests on
     `importlib.util.find_spec(...)` so unpatched HEAD exits pytest rc=1,
     never rc=2.
   - `--verify` and `--census` are ALWAYS separate compiler invocations
     whenever pixel_page_compile.py runs (not triggered by this rung,
     stated for batch uniformity).
   - OS temp/scratch only via
     `tempfile.TemporaryDirectory(prefix="flashx_fuzz_")`; never commit
     fuzz/compile artifacts or `.hypothesis/`.
   - Existing golden fixtures byte-stable; clean-room law binding; the
     builder never mutates `.factory/`.
   - Never weaken a gate: any threshold change voids this ticket.

## Acceptance Gates (RED-first)

Gate command:
`cd /home/jericho/projects/zion/projects/flashx && PYTHONPATH=src /home/jericho/.local/bin/pytest -q tests/test_author_rung038.py tests/test_bridge_rung038.py`

Falsifiable criteria:
1. Parity: budget_from_spec(export_pixel_page_spec(doc)) equals
   Author.budget() on an equivalent Author-built document for a fixed
   multi-page fixture (exact dict equality — floats/ints included).
2. Over-cap reporting: a document whose pool bytes exceed POOL_CAP
   yields budget_from_spec pool_bytes.used > pool_bytes.max WITHOUT
   raising; Author's own gate still raises (unchanged behavior).
3. dispatch(doc, "budget", state) returns the same dict as
   budget_from_spec(export_pixel_page_spec(doc)).
4. Chrome indicator renders the three live ratios (widgets used/max,
   pool used/max, clr used/max) — asserted on the rendered chrome state.

RED failure evidence: on unpatched HEAD the repro test branches on
`importlib.util.find_spec` (module/function absent) and asserts False —
pytest rc=1 with the named assertion; rc=2 (collection error) is REFUSED.

## Definition of done

- All gates GREEN; receipt at `.factory/receipts/rung038.md` stating
  what was landed, the exact gate commands run, and their output.
- "What PASS does NOT prove" fence in the receipt (e.g., PASS does not
  prove the WebKit GUI renders the indicator visually — headless bridge
  + chrome-state asserts only; PASS does not prove rung039/040 consume
  the contract correctly — that is their scope).
- Never-weaken-guard clause: no existing test, gate, or fixture was
  weakened to make this pass; existing suites still pass.
- Commit per sub-step; commit scope enumerates exact paths.
- Deliberately not added: an IR->blueprint decompiler (the charter R036
  number was consumed by rts-harness Stage 1; no Document->blueprint
  path exists, so the budget projection derives from the spec export
  instead); API/CLI surface beyond the locked "budget" command.
