# rung011 — surface layout repair + CLI document loading

## Goal

Fix two verified layout defects in the emitted editor surface (caught
by semantic review of the R001-R010 landing; headless tests missed
both because they pin bytes, not rendered geometry):

1. CSS Grid cell collision (src/flashx_shell/surface.py:450-457):
   - #props (grid-column: 2 / 4, row 3) overlaps #panels
     (grid-column: 3, rows 2 / 4) at cell (3, 3) — Properties covers
     the bottom of Color Swatches.
   - #tools stops at rows 1 / 3 (empty row under it); #timeline spans
     columns 2 / 4 over the right panel column.
   - REQUIRED grid per docs/UI_SPEC.md and the SHELL_PROBE layout:
       #tools    col 1, rows 1 / 4 (full height)
       #timeline col 2, row 1
       #stage    col 2, row 2
       #props    col 2, row 3
       #panels   col 3, rows 1 / 4 (full height)
2. Stage canvas overflow (src/flashx_shell/surface.py:507-540):
   - #stage-frame is height: 100% in normal flow and
     <canvas id="tween-canvas"> sits below it WITHOUT
     position: absolute (unlike #selection-overlay), pushing it out
     of #stage. Fix: #tween-canvas gets position: absolute; top: 0;
     left: 0 (same treatment as #selection-overlay). If the
     stage-frame iframe and canvases need explicit stacking, use
     z-index with a comment (bundle iframe below, overlay canvases
     above).

Also (small, same rung): CLI document loading in
src/flashx_shell/app.py — `main(argv=None)` accepts an optional
positional path to a flashx-json document; when given, the surface is
built from `flashx_ir.persistence.load(path)` (FormatError propagates
with a clear message, exit code 2); when absent, the empty default
document (current behavior).

## Stages

1. RED: add tests/test_surface_layout.py pinning the CORRECTED grid
   declarations (parse the emitted <style> lines and assert each
   region's grid-column/grid-row exactly as specified above; assert
   #tween-canvas carries position: absolute) + an app.main argv test
   (load path vs default). These tests FAIL on the current emission.
2. GREEN: fix surface.py + app.py until the full suite passes.
3. Golden-master refresh: the surface bytes change — update EVERY
   affected golden master in ONE deliberate pass per
   docs/E2E_FIXTURE.md ("Regenerating the masters" recipe; masters
   live in tests/test_e2e_golden.py and any surface-pinning tests in
   tests/test_shell_surface.py / test_selection.py / test_panels.py).
   Run the recipe, diff, update with a comment naming rung011.
4. Receipt: what PASS proves / does not (grid declarations + argv
   loading; no live browser render in tests — visual confirmation is
   the Arc-2 dogfood pass).

## Constraints

- Determinism laws unchanged; emission stays byte-stable.
- The corrected grid MUST match the numbers above exactly (they come
  from the probe + UI_SPEC, not taste).
- Golden-master updates only via the documented recipe, commented.
- No assets, no reference access (clean-room law binding).
- Do not touch .factory/ queue state or config.
- RED-LEG IDIOM (mandatory): branch the repro on the new test file's
  subject — here the rung FIXES existing code, so the repro asserts
  the WRONG current state:
      def test_surface_layout_red_leg():
          # on HEAD the grid is wrong: #tools is 1/3, #timeline 2/4,
          # #props 2/4, #tween-canvas lacks position:absolute
          html_out = surface_html(_rich_doc())
          assert 'grid-row: 1 / 4' in html_out, "layout defect present (RED leg)"
  (i.e. the repro asserts the FIXED state and fails on HEAD — no
  find_spec branch needed; the subject already exists.)
