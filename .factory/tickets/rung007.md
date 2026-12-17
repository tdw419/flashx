# rung007 — timeline grammar

## Goal

Timeline model + emitted surface: layers (add/delete/rename/eye/lock),
frames, keyframes (F5 frame / F6 keyframe / F7 blank keyframe), and
playhead scrub — Flash MX behavior per docs/UI_SPEC.md layer 1, model
only (headless-testable, no gi).

Deliverables:

- `src/flashx_shell/timeline.py` (PURE PYTHON), operating on the
  flashx_ir Document:
  - `add_layer(doc, name=None) -> Layer` (appends above current,
    Flash numbering: "Layer 2" style default names; unique).
  - `delete_layer(doc, layer)` (refuses deleting the last layer —
    Flash behavior).
  - `rename_layer(layer, name)`; `set_visible(layer, bool)` (eye);
    `set_locked(layer, bool)` (lock) — visibility/lock are render and
    edit gates, model carries the flags.
  - Frame ops on a layer's Timeline: `insert_frame(timeline, index)`
    (F5: extends duration, no new keyframe), `insert_keyframe(timeline,
    index)` (F6: copies previous keyframe content), `insert_blank_
    keyframe(timeline, index)` (F7: empty keyframe). Each op validates
    index bounds and is idempotent-safe (re-F5 at same index extends,
    not duplicates).
  - `playhead_scrub(doc, frame)` -> per-layer active shape snapshot:
    returns the set of instances visible at that frame (from the
    nearest keyframe at or before the playhead per layer).
- `src/flashx_shell/surface.py`: extend the emitted HTML — timeline
  region renders layer rows (name, eye, lock, frame cells for the
  first N frames, N=20, keyframe cells marked) and the playhead at
  frame 1. Byte-determinism as prior rungs; update stale golden
  masters deliberately (one place, commented).
- `tests/test_timeline.py`: golden tests — default layer naming and
  ordering, last-layer delete refusal, F5/F6/F7 semantics (content
  copy vs blank, duration extension), scrub snapshot per layer,
  determinism of surface bytes.

## Stages

1. RED: add tests/test_timeline.py (fails: module does not exist).
2. GREEN: implement timeline.py + surface extension until the suite
   passes.
3. Receipt: what PASS proves / does not (model + emitted HTML; no
   keyboard wiring, no live scrub interaction, no tween interpolation
   — rung008).

## Constraints

- Pure Python (no gi); operates only through the public IR API
  (flashx_ir.model) — do not reach into private internals; if the IR
  lacks an op (e.g. blank keyframe flag), EXTEND THE IR with a
  documented, tested field instead of faking it.
- Keyboard semantics (F5/F6/F7) are named in the model methods; the
  wiring is a later rung.
- No assets, no reference access (clean-room law binding).
- Do not touch .factory/ queue state or config.
- RED-LEG IDIOM (mandatory): branch the repro on the new module —
      import importlib.util
      HAS_TL = importlib.util.find_spec("flashx_shell.timeline") is not None
      if not HAS_TL:
          def test_timeline_red_leg():
              assert False, "flashx_shell.timeline not implemented yet (RED leg)"
      else:
          ... frame-op + scrub tests ...
