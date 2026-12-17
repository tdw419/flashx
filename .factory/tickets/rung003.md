# rung003 — HTML5 canvas scene bundle exporter

## Goal

Add a deterministic HTML5 canvas scene bundle emitter over the IR:
`src/flashx_ir/export_bundle.py` exposing
`export_bundle(doc) -> str` returning a self-contained HTML page whose
inline `<script>` draws the document onto a `<canvas>` with plain
Canvas2D calls (no frameworks, no external assets).

Required behavior:

- Canvas element sized to the stage (width/height attributes), page
  background fill from the Document.
- Layers render in order; PlacedInstance draws its Shape at its depth
  slot through the transform matrix (use setTransform with a, b, c, d,
  e, f in canvas order; compose parent/child matrices the same way the
  SVG exporter does).
- QuadraticEdge outlines emit `moveTo`/`quadraticCurveTo` pairs —
  quadratic Bezier is native to Canvas2D, no flattening.
- Fill (RGBA) and stroke (width + RGBA) become fillStyle/strokeStyle
  css color strings `rgba(r, g, b, a)` with a in 0..1 (2-decimal
  rounding); alpha 255 renders as the plain `rgb(r, g, b)` form.
- Determinism: identical Document -> byte-identical bundle. Fixed float
  formatting, stable statement order, no timestamps, no minifier.
- Reuse: the transform math and float formatting conventions should
  match src/flashx_ir/export_svg.py (same _fmt rounding, same matrix
  composition semantics) so the two exporters stay visually equivalent.

## Stages

1. RED: add tests/test_bundle.py — golden-master tests pinning EXACT
   bytes for: (a) empty document, (b) one shape at depth 1 with
   transform, (c) quadratic curve path statements, (d) LibrarySymbol
   instance nesting (drawn through composed transform), (e)
   determinism (export twice, byte-equal), (f) rgba vs rgb color forms.
2. GREEN: implement export_bundle.py until the full suite passes.
3. Receipt: what PASS proves / does not (no animation loop, no tween
   rendering, no event wiring — static scene only).

## Constraints

- Stdlib-only emitter; the BUNDLE output is JS/HTML but the exporter
  itself is plain Python string emission (no json module variance).
- Golden masters are literal strings in the test file, computed once.
- No assets, no reference access (clean-room law binding).
- Do not touch .factory/ queue state or config.
- RED-LEG IDIOM (mandatory): branch the repro on the new module —
      import importlib.util
      HAS_EXP = importlib.util.find_spec("flashx_ir.export_bundle") is not None
      if not HAS_EXP:
          def test_export_bundle_red_leg():
              assert False, "export_bundle not implemented yet (RED leg)"
      else:
          ... golden-master tests ...
