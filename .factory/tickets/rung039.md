# rung039 — Arc 3 / R039: one-click Export -> .rts.png + live ASCII preview hook in flashx_shell bridge

## Provenance (Brake #3)

- Charter: `docs/CHARTER.md` Arc 3 / Rung R039 ("One-click Export ->
  .rts.png + live ASCII preview hook in flashx_shell bridge routed
  through canonical flashx_author gates").
- Landed prior art: rung013 (pixel_page bridge — IR -> spec ->
  .rts.png), rung025 (flashx_author build/check CLI), rung029
  (flashx_author_preview deterministic ASCII previewer) — receipts
  `.factory/receipts/rung026.md` .. `rung029.md`.

## Read first

- `docs/CHARTER.md` (Arc 3 section)
- `docs/AUTHOR_SDK_SPEC.md`
- `.factory/receipts/rung038.md` (locked budget contract this rung consumes)
- `src/flashx_ir/export_pixel_page.py` — export_pixel_page_spec /
  write_spec / compile_rts
- `src/flashx_author_preview.py` — render_spec_ascii (public entry point)
- `src/flashx_shell/bridge.py` — dispatch/encode_reply/_h_* convention
- `src/flashx_shell/app.py` — where menu/button actions bridge commands

## Existing Tech & Prior Art

`flashx_shell` bridge (headless-testable dispatch), `flashx_ir`
export_pixel_page (spec + compile_rts), `flashx_author_preview`
(render_spec_ascii), `flashx_author` gate stack, `pixel_page_compile.py`
(separate --verify / --census passes — read-only).

## Scope

ALLOWED:
- `src/flashx_shell/bridge.py`: add "export_rts" and "preview_ascii"
  commands per the locked contract below.
- `src/flashx_shell/` chrome (app.py / surface.py / panels.py as fits):
  Export button -> "export_rts"; preview pane/hook -> "preview_ascii"
  wired into the existing re-render loop.
- `tests/test_bridge_rung039.py`.

MUST-NOT-TOUCH (explicit exclusions): pixel_page_compile.py (read-only, invoked as subprocess only);
flashx_author_preview internals; flashx_author emission changes; golden
fixtures; `.factory/` mutations by the builder; clean-room law binding.

## Laws & Contracts (hard) — interfaces LOCKED (scope guards) — interfaces LOCKED (scope guards: Arc 3 batch rung038/039/040)

Interface signatures frozen BEFORE any builder starts; rung040 consumes
them verbatim; no rung may rename or reshape them. (Shared block —
identical text in rung038/039/040 tickets.)

1. `flashx_author.budget_from_spec(spec: dict) -> dict` (rung038 adds it;
   rung039/040 consume it): same dict shape as Author.budget(); derived
   from the SAME gate helpers (pool formula, api: endpoint rule,
   clear-rect formula) via shared module-level helpers; reports, never
   raises, on over-cap input; additive only.
2. flashx_shell bridge commands (rung038 adds "budget"; rung039 adds the
   two below; rung040 consumes all three):
   - "export_rts" args {"path": str} -> pipeline:
     export_pixel_page_spec(doc) -> write spec to a tempfile ->
     `pixel_page_compile.py --verify` (rc gate) -> `--census` SEPARATE
     invocation (never chained in one run) -> compile_rts -> only then
     place artifacts at the user-visible "path". Success reply
     {"ok": true, "out": <path>, "verify": "pass", "census": "pass"};
     on ANY gate/compile failure reply {"ok": false, "error": <msg>}
     and NO .rts.png and NO spec left at the user path (fail closed).
   - "preview_ascii" args {} -> reply
     {"ascii": render_spec_ascii(export_pixel_page_spec(doc))} — the
     existing public flashx_author_preview entry point; no preview
     re-implementation in the shell.
   - Handlers `_h_export_rts(doc, args, state)` /
     `_h_preview_ascii(doc, args, state)` registered in the bridge
     dispatch table; replies via encode_reply; headless-testable through
     decode_and_dispatch (no WebKit needed).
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
`cd /home/jericho/projects/zion/projects/flashx && PYTHONPATH=src /home/jericho/.local/bin/pytest -q tests/test_bridge_rung039.py`

Falsifiable criteria:
1. Happy path: dispatch "export_rts" on a small valid doc with a tmp
   path -> ok:true, the .rts.png exists and is non-empty, and two
   exports of the identical doc are byte-identical (determinism).
2. Fail-closed: a doc whose spec trips a compiler gate (e.g., clear-rect
   overflow constructed in the test) -> ok:false, no file at "path", no
   leftover spec at the user path.
3. Separate passes: the compiler runner (monkeypatched recorder) shows
   --verify and --census as TWO distinct invocations, verify first.
4. preview_ascii reply equals render_spec_ascii(spec) byte-for-byte.

RED failure evidence: on unpatched HEAD the repro test branches on
`importlib.util.find_spec` (handlers absent) and asserts False — pytest
rc=1 with the named assertion; rc=2 is REFUSED.

## Definition of done

- All gates GREEN; receipt at `.factory/receipts/rung039.md`.
- "What PASS does NOT prove" fence (e.g., PASS does not prove WebKit
  renders the button/pane visually; PASS does not prove the compiled
  .rts.png behaves correctly inside Geometry OS at runtime — only that
  the canonical gates passed and bytes are deterministic).
- Never-weaken-guard clause; existing suites still pass.
- Commit per sub-step; commit scope enumerates exact paths.
- Deliberately not added: a GUI file-picker implementation (headless
  bridge takes the path argument; app wiring uses the existing action
  plumbing); glyph/BTAB export hooks (rung037's exporter is a separate
  CLI, not a bridge command here).
