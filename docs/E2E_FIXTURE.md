# E2E milestone fixture — rung010 golden masters

The fixed rich document every rung010 golden master was computed from.
Defined as `_rich_doc()` in `tests/test_e2e_golden.py` (single source
of truth — this page documents it, it does not restate the code).

## Fixture document

- Stage: 320x240, 24 fps, background rgb(16, 32, 64).
- Library (3 symbols, 2-level nesting):
  - `spark`: 3-edge quadratic outline, fill rgb(255,224,64), stroke
    1.5 rgb(64,32,0).
  - `dot`: 3-edge quadratic outline, fill rgba(255,0,0,200).
  - `gem`: 3-edge quadratic outline, fill rgba(0,128,255,180);
    places `dot` twice at scale 0.5 (alpha 220 / 160, depths 1-2) —
    the symbol-in-symbol nesting case.
- Scene layers (2):
  - `bg` (10 frames): `gem` at KF0 (identity, at 80,60) -> KF5
    (scale 1.5, at 180,100, alpha 128); motion TweenSpan 0-5 with
    ease_in.
  - `fx` (10 frames): `spark` at KF2 (scale 2, at 240,180, alpha
    200) -> KF8 BLANK; shape TweenSpan 2-8 with ease_out.

## Pinned artifacts (exact bytes, literal in tests)

1. Saved document JSON — `test_golden_saved_document_json` (canonical
   text: sorted keys, 2-space indent, format header, trailing newline).
2. SVG export — `test_golden_svg_export`.
3. Canvas bundle — `test_golden_canvas_bundle`.
4. Editor surface — `test_golden_editor_surface_bytes` (embeds the
   canonical JSON under `<script id="document-data">`).

Plus behavioral pins: full-pipeline round-trip byte-equality
(`test_full_pipeline_roundtrip_bytes`) and distinctness
(`test_distinct_inputs_produce_distinct_bytes`).

## Regenerating the masters

The masters are literals in `tests/test_e2e_golden.py`. To recompute
after a deliberate format change:

    cd /home/jericho/projects/zion/projects/flashx
    PYTHONPATH=src /usr/bin/python3 - <<'EOF'
    import sys; sys.path.insert(0, "tests")
    from test_e2e_golden import _rich_doc
    from flashx_ir.persistence import canonical_text
    from flashx_ir.export_svg import export_svg
    from flashx_ir.export_bundle import export_bundle
    from flashx_shell.surface import surface_html
    doc = _rich_doc()
    for name, fn in [("JSON", lambda: canonical_text(doc)),
                     ("SVG", lambda: export_svg(doc)),
                     ("BUNDLE", lambda: export_bundle(doc)),
                     ("SURFACE", lambda: surface_html(doc))]:
        open(f"/tmp/golden_{name}.txt", "w").write(fn())
        print(name, "->", f"/tmp/golden_{name}.txt")
    EOF

Diff against the test literals, update them in ONE place with a
comment, and run the full suite. Golden-master edits are deliberate
events, never drive-by fixes.
