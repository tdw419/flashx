# Tier 3 compile receipt — first real .rts.png from the SDK track

Date: 2026-12-20. All artifacts in scratch (clean-room law: never
committed): /home/jericho/.hermes/cache/scratch/flashx_rts/

## What worked (end-to-end chain proven, colorless)

- Input: tests/_fixtures/rung019_zone_manager_golden.json (rung019
  golden, 3 pages / 24 widgets / 6 actions) with the 24 "color" keys
  stripped (zone_manager_nocolor.json in scratch).
- Chain: flashx_ir.export_pixel_page.compile_rts()
  -> glyph_assemble_words (pixel_page.glyph -> base words, rc=0)
  -> programs/pixel_page_compile.py (spec + base words -> .rts.png)
- Output: zone_manager_nocolor.rts.png — 4096x4096 8-bit RGBA PNG,
  133,044 bytes, manifest with spec_sha256 / png_sha256 /
  widget_table_sha256 / pool_sha256, 24-widget table, 6 actions.
- geometry_os_glyph was NOT modified: compile_rts hard-codes
  <repo>/systems/infinite_map_rs/target/release/glyph_assemble_words
  and only a DEBUG binary exists there (built 2026-12-19 17:54), so a
  symlinked toolchain mirror in scratch
  (flashx_toolchain_mirror/...) satisfied the probe via
  FLASHX_GLYPH_REPO. Real binaries exercised through symlinks.

## The one Tier 3 blocker (measured, exact)

Consumer-side color parse gap — programs/pixel_page_compile.py:232-236:

    color = w.get("color", "#ffffff")
    r = int(color[1:3], 16)   # expects "#rrggbb" STRING

flashx's PINNED wire format (rung018 adjudication) is
"color": [r, g, b] ints. Feeding the golden fixture verbatim fails:

    pixel_page_compile rc=1: TypeError: int() can't convert
    non-string with explicit base  (pixel_page_compile.py:234)

So: everything EXCEPT color rendering compiles today. The consumer
currently renders every widget #ffffff (all-white), matching the
known symptom. The Tier 3 GO decision for geometry_os_glyph is a
format delta, exactly two options:

  A. Consumer adds array parsing ([r, g, b] ints 0-255) — keeps the
     pinned format, small local change.
  B. Flashx emitter switches to "#rrggbb" strings — would unpin the
     rung018 wire contract and churn goldens; NOT recommended.

## Follow-ups

- geometry_os_glyph GO: option A per the handoff brief at the end of
  docs/AUTHOR_SDK_SPEC.md.
- Optional flashx-side: export_pixel_page.py could probe debug AND
  release assembler paths (or accept FLASHX_GLYPH_ASSEMBLER env) so
  the dogfood live branch runs without a mirror. Additive, skip-free.
