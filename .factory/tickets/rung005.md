# rung005 — stage selection grammar

## Goal

Selection on the stage surface: click / shift-click / marquee, selection
handles, and per-type Properties field sets, per docs/UI_SPEC.md layer 1
(as measured from the reference — behavior only, clean-room).

Deliverables:

- `src/flashx_shell/selection.py` (PURE PYTHON, no gi): the selection
  MODEL + geometry, UI-independent so it stays headless-testable:
  - `Selection` class: ordered set of placed-instance ids; hit testing
    against instance bounding boxes computed from shape outlines under
    the composed transform (axis-aligned bbox of transformed points).
  - click: select topmost instance whose bbox contains the point
    (topmost = highest depth slot).
  - shift-click: toggle membership preserving first-selected order.
  - marquee(rect): select every instance whose bbox intersects the rect.
  - handles: 8 handle points (4 corners + 4 edge midpoints) of the
    selection's combined bbox, exposed as `handles(bbox) -> [(x, y,
    role)]` with roles nw/n/ne/e/se/s/sw/w.
- `src/flashx_shell/properties.py` (PURE PYTHON): per-type field sets —
  `fields_for(instance) -> [(name, kind, value)]`: Shape instances get
  fill/stroke/stroke-width fields; PlacedInstance of a symbol gets
  x/y/width/height (from bbox); document-level (no selection) gets
  stage size + fps + background. Field VALUES derive from the IR —
  no invented state.
- `src/flashx_shell/surface.py`: extend the emitted HTML with (a) a
  selection overlay layer (canvas-drawn handles via the bundle's
  script — emit handle positions as JSON data the page script reads),
  (b) a properties region rendering the current field set as read-only
  fields. Keep byte-determinism (sorted, stable emission).
- `tests/test_selection.py`: geometry golden tests — hit-test order,
  shift-toggle, marquee, handle positions for a known bbox; properties
  field sets for shape/symbol/none; determinism of the extended
  surface bytes (existing rung004 golden masters must keep passing —
  surface changes update those masters deliberately, one place, with a
  comment).

## Stages

1. RED: add tests/test_selection.py (fails: modules do not exist).
2. GREEN: implement selection.py + properties.py + surface extension
   until the full suite passes.
3. Receipt: what PASS proves / does not (model + emitted HTML only; no
   live mouse-event wiring in WebKit — that is rung006+; no resize/
   move drag logic).

## Constraints

- Pure Python for model modules (no gi); determinism laws as prior
  rungs (fixed float formatting via the shared conventions).
- No assets, no reference access (clean-room law binding).
- Do not touch .factory/ queue state or config.
- RED-LEG IDIOM (mandatory): branch the repro on the new modules —
      import importlib.util
      HAS_SEL = importlib.util.find_spec("flashx_shell.selection") is not None
      if not HAS_SEL:
          def test_selection_red_leg():
              assert False, "flashx_shell.selection not implemented yet (RED leg)"
      else:
          ... geometry + field-set tests ...
