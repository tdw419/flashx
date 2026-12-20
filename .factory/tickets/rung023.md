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

## Tests (RED first)

- 3 pages x 12 widgets (36 total, 12/page) now REJECTED at write_spec
  with a doc-total message; 24 total still passes (golden).
- Text pool overage (long texts summing past 1024) rejected naming
  the byte count; a 24-widget doc with short text passes.
- Widget at y=210 rejected with the WIN_H=200 message; y=199 passes.
- compile_rts resolves a debug-path assembler (symlink fixture in
  tmp_path) and honors FLASHX_GLYPH_ASSEMBLER.
