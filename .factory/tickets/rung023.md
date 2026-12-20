# rung023 — compiler-cap parity: author-time gates match pixel_page_compile exactly

Grounded in the Tier 3 compile receipt (docs/TIER3_COMPILE_RECEIPT.md,
measured against geometry_os_glyph's programs/pixel_page_compile.py).
flashx_author's gates must predict compiler acceptance EXACTLY —
check() saying OK and the compiler crashing is the failure mode this
rung kills. All constants verified at exact lines:

- MAX_WIDGETS = 32 is DOC-TOTAL (compiler :248, widget table fixed at
  32*20 bytes) — flashx_author currently enforces 32 PER PAGE, so a
  3-page/36-widget doc passes check() and crashes the compiler.
- POOL_CAP = 1024 (compiler :60/:253): combined ASCII bytes of all
  widget text + api: endpoint strings — not gated author-time today.
- WIN_W/WIN_H = 256/200 (compiler :75): mailbox coords allow 0..255
  but only y<200 is visible. Author(255, 255) puts footer_band
  content off-screen.

## Deliverable (src/flashx_author.py, additive gates)

1. DOC-TOTAL widget cap 32 enforced at write_spec() across all pages
   (keep MAX_WIDGETS_PER_PAGE=32 too — both must hold; per-page stays
   as-is for compat).
2. POOL_CAP: author-time check summing len(text.encode('ascii')) for
   every widget + every api: endpoint name against 1024; a clear
   AuthorMailboxError subclass (AuthorPoolError) naming the overage.
3. Visible-window check: warn-or-error (error, matching the "make
   invalid documents unrepresentable" law) when any widget rect
   extends below y=200 or beyond x=256 — cite WIN_H/WIN_W in the
   message so authors know why Author(255, 255) footers vanish.
4. compile_rts() assembler resolution: probe target/release THEN
   target/debug glyph_assemble_words, plus an explicit
   FLASHX_GLYPH_ASSEMBLER env override — removes the scratch-mirror
   workaround from the receipt.
5. docs/AUTHOR_SDK_EXAMPLES.md: document Author(255, 200) as the
   canonical authoring size (WIN_H=200 visible window).

## Laws (hard)

- Existing gates unchanged; rung019 golden fixtures stay byte-stable
  (24 widgets total, so the new doc-total cap passes them).
- Skip-free hermetic tests; public model APIs only (rung007).

## Pre-flight amendments (relay audit, all verified against code)

1. **AUTHORIZED MIGRATION — 3 existing sites use y > 200 and WILL fail
   the new gate; the builder MUST update them in the same rung:**
   - docs/AUTHOR_SDK_EXAMPLES.md build() example (Author(240, 240) +
     footer_band(12) → y=228..240; linted by
     test_example_block_runs_through_cli) → migrate to Author(240, 200),
     expect footer == (0, 188, 240, 12).
   - tests/test_author_rung020.py test_flow_rects_feed_widget_gates_green
     (Author(255, 255), asserts footer == (0, 239, 255, 16), widget at
     y=241..253) → Author(255, 200), expect footer == (0, 184, 255, 16).
   - tests/test_author_rung020.py test_footer_band_rejects_at_255_boundary
     (Author(255, 255), footer_band(16), PANEL A at y=241..253) →
     Author(255, 200); its WIDTH-overflow assertions (x + w > 255) stay
     valid unchanged — the mailbox x cap remains 255, only the height
     gate is new.
2. **Exact POOL_CAP formula** (compiler pool_add has NO widget-text
   dedup — pool.extend per call; api endpoints are stripped of the
   "api:" prefix and deduplicated BEFORE pool_add, :196-198):
       pool_bytes = (
           sum(len(w.text.encode("ascii"))
               for p in self.pages for w in p.widgets)
           + sum(len(ep[len("api:"):].encode("ascii"))
                 for ep in self._api_endpoints)
       )
   Gate: pool_bytes <= 1024. Match this EXACTLY — dedup divergence in
   either direction breaks compiler parity.
3. **Boundary law: gate is y + h <= 200 (not y < 200).** Tests must
   cover: rect=(8, 188, 40, 12) passes (y+h=200 exactly), rect=(8, 199,
   10, 1) passes, rect=(8, 195, 40, 12) FAILS (y+h=207), y=210 FAILS.
   Error message must cite WIN_H=200 / pixel_page_compile.py:75 so
   authors know the footer vanished for a visible-window reason. Note
   in the ticket for the builder: this is a VISIBILITY gate (D-table
   window 256x200 — content below y=200 compiles but renders
   off-screen), not a compiler-crash parity gate like #1/#2.

## Tests (RED first)


- 3 pages x 12 widgets (36 total, 12/page) now REJECTED at write_spec
  with a doc-total message; 24 total still passes (golden).
- Text pool overage (long texts summing past 1024) rejected naming
  the byte count; a 24-widget doc with short text passes.
- Widget at y=210 rejected with the WIN_H=200 message; y=199 passes.
- Boundary quadruple per amendment 3: (8,188,40,12) OK, (8,199,10,1) OK,
  (8,195,40,12) FAIL, (8,210,10,1) FAIL — all at write_spec time.
- The 3 migrated sites (examples doc + 2 rung020 tests) pass under the
  new gate with the exact footer tuples pinned in the amendments.
- compile_rts resolves a debug-path assembler (symlink fixture in
  tmp_path) and honors FLASHX_GLYPH_ASSEMBLER.
