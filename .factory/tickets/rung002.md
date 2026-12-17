# rung002 — deterministic SVG exporter

## Goal

Add a deterministic SVG emitter over the rung001 IR: the first core
output format (per docs/UI_SPEC.md section 6 "OUTPUT FORMAT (DECIDED)"
— modern format first, SWF6 as a later rung). Module:
`src/flashx_ir/export_svg.py` exposing `export_svg(doc) -> str`.

Required behavior:

- Render a Document to a standalone `<svg>` element: width/height from
  the stage, viewBox "0 0 W H", background fill from the Document.
- Layers render in order; PlacedInstance renders its Shape at its depth
  slot, honoring the transform matrix (matrix application to coordinates).
- QuadraticEdge outlines emit `<path d="M x y Q cx cy x y ... Z">`
  segments (quadratic Bezier is native to SVG — no flattening).
- Fill (RGBA) and stroke (width + RGBA) map to fill/fill-opacity/
  stroke/stroke-width/stroke-opacity attributes; alpha 255 omits the
  opacity attribute (byte-stability over generality).
- Determinism: identical Document -> byte-identical SVG (stable
  attribute order, fixed float formatting — e.g. round to 2 decimals,
  no locale dependence, no timestamps).

## Stages

1. RED: add tests/test_svg.py — golden-master tests pinning EXACT bytes
   for: (a) empty document, (b) one shape at depth 1 with transform,
   (c) quadratic edge path data, (d) symbol nesting via PlacedInstance
   of a LibrarySymbol shape, (e) determinism (export twice, byte-equal).
2. GREEN: implement export_svg.py until the full suite passes.
3. Receipt: what PASS proves / does not (no canvas bundle yet, no
   editor wiring, no tween rendering).

## Constraints

- Stdlib-only; no third-party deps; no xml.etree pretty-printing that
  varies between Python versions (emit strings directly).
- Golden masters are computed once and pinned as literal strings in the
  test file — not generated at test time.
- No assets, no reference access (clean-room law binding).
- Do not touch .factory/ queue state or config.
- RED-LEG IDIOM (mandatory): the verifier's RED gate runs your ```test
  block on the UNPATCHED tree and requires pytest rc=1 (assertion
  failure). flashx_ir EXISTS on HEAD now, so branch on the new module:
      import importlib.util
      HAS_EXP = importlib.util.find_spec("flashx_ir.export_svg") is not None
      if not HAS_EXP:
          def test_export_svg_red_leg():
              assert False, "export_svg not implemented yet (RED leg)"
      else:
          ... golden-master tests ...
  (find_spec on a submodule works because the parent package imports.)
