# rung001 — internal IR document model

## Goal

Create the `flashx_ir` Python package: the canonical internal
representation aligned with Flash authoring semantics (per
docs/UI_SPEC.md section 6 "INTERNAL IR REQUIREMENT"). Required model
elements, each a small dataclass with JSON (de)serialization and
round-trip tests:

- Document: stage width/height (default 550x400), frame rate (default
  12 fps), background color, root Scene containing layers and a library.
- Layer: ordered display-list depth slots (int depth -> placed object).
- LibrarySymbol: named symbol owning a nested Timeline (symbol-in-symbol
  nesting must round-trip at least two levels deep).
- Timeline: ordered frame sequence; Keyframe at frame index; TweenSpan
  (motion | shape) referencing start/end keyframes.
- PlacedInstance: symbol reference + transform matrix + depth.
- QuadraticEdge: quadratic Bezier segment (control + end points),
  composable into shape outlines; used by Shape records.
- Shape: fill color (RGBA), stroke (width + RGBA), outline of
  QuadraticEdges.

Constraints: stdlib-only Python (no third-party deps); JSON output must
be deterministic (stable key order, no timestamps); every model class
round-trips exactly (test: serialize -> deserialize -> serialize ->
byte-equal). Package layout: src/flashx_ir/ with tests under tests/.

## Stages

1. RED: add tests/test_ir.py pinning construction + JSON round-trip of
   every model element (fails: package does not exist).
2. GREEN: implement src/flashx_ir/model.py (+ __init__) until the full
   suite passes.
3. Receipt: .factory/receipts/rung001.md naming what PASS proves and
   what it does not (e.g. no exporter yet, no editor wiring).

## Constraints

- Stdlib-only; deterministic JSON (sorted keys, no NaN, no timestamps).
- No assets, no reference access (clean-room law binding).
- Do not touch .factory/ queue state or config; builder commits code +
  receipt only.
- RED-LEG IDIOM (greenfield repos, mandatory): the verifier's RED gate
  runs your ```test block on the UNPATCHED tree and requires pytest rc=1
  (assertion failure). A bare `import flashx_ir` there is a collection
  error (rc=2) and the gate REFUSES it. Branch the repro:
      import importlib.util
      HAS_PKG = importlib.util.find_spec("flashx_ir") is not None
      if not HAS_PKG:
          def test_flashx_ir_red_leg():
              assert False, "flashx_ir not implemented yet (RED leg)"
      else:
          ... real construction/round-trip tests ...
  so the same file is rc=1 on HEAD and a full suite after the patch.
