# rung008 — tween spans

## Goal

Motion and shape tween spans: IR model with render-time interpolation
plus the timeline span UI. Flash behavior: a tween span starts at a
keyframe, ends at the next keyframe, and interpolates instance state
(motion) or shape geometry (shape) across intermediate frames.

Deliverables:

- IR extension in `src/flashx_ir/model.py` (tested, documented — the
  TweenSpan dataclass already exists from rung001; extend it to carry
  what interpolation needs if anything is missing):
  - TweenSpan kind `motion`: interpolated properties are the instance
    transform matrix (position/scale/rotation components) and alpha.
  - TweenSpan kind `shape`: interpolates shape geometry — outline
    point counts must MATCH for interpolation (document the pairing
    rule: quadratic edges interpolate control/end points pairwise;
    mismatched outlines refuse to interpolate and render as the start
    shape until the end keyframe).
  - Easing: linear default; `ease(t) -> t` hook with a quadratic
    ease-in/ease-out pair (deterministic formulas).
- `src/flashx_shell/tween.py` (PURE PYTHON):
  - `interpolate(span, frame) -> PlacedInstance` — motion: lerped
    matrix components + alpha at eased t; shape: pairwise-lerped edge
    points (float formatting via the shared _fmt conventions).
  - `snapshots_at(doc, frame) -> [PlacedInstance]` — the full
    document state at an arbitrary frame: every layer's instances,
    with tween spans rendering through interpolate and non-span
    frames through the rung007 scrub rules.
- `src/flashx_shell/surface.py`: timeline span UI — tween spans render
  in frame cells as an arrowed band (stable glyph emission); the
  emitted page script gains a `renderFrame(n)` entrypoint that
  redraws the canvas from embedded per-frame-derivable data (emit the
  span endpoints as JSON; interpolation math in plain JS mirroring
  tween.py semantics — both sides deterministic).
- `tests/test_tween.py`: golden tests — motion matrix lerp at t=0,
  0.5, 1 with easing; shape pairwise lerp; mismatch refusal;
  snapshots_at with mixed span/static layers; JS/Python semantic
  equivalence spot-check (compute one midpoint both ways in the test
  and assert equality after _fmt rounding); determinism of surface
  bytes.

## Stages

1. RED: add tests/test_tween.py (fails: module does not exist; IR
   fields missing).
2. GREEN: implement IR extension + tween.py + surface span UI until
   the suite passes.
3. Receipt: what PASS proves / does not (interpolation + emitted UI
   data; no live scrub-while-playing loop, no color tweening, no
   motion paths along curves).

## Constraints

- Interpolation formulas deterministic and shared between the Python
  model and the emitted JS (same rounding, same easing) — golden-test
  the equivalence.
- IR extensions must round-trip through the existing JSON
  serialization (extend rung001's round-trip tests in place).
- No assets, no reference access (clean-room law binding).
- Do not touch .factory/ queue state or config.
- RED-LEG IDIOM (mandatory): branch the repro on the new module —
      import importlib.util
      HAS_TW = importlib.util.find_spec("flashx_shell.tween") is not None
      if not HAS_TW:
          def test_tween_red_leg():
              assert False, "flashx_shell.tween not implemented yet (RED leg)"
      else:
          ... interpolation tests ...
