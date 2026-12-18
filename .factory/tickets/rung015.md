# rung015 — live timeline + playback wiring

## Goal

The timeline panel becomes live: layer/eye/lock/insert ops and playhead
scrub through the rung012 bridge, and Play runs a real tweened
playback loop on the stage surface.

## Contract source (rung012 — do not reshape)

- dispatch(doc, command, state) -> (doc', state', changed, reply);
  EditState gains NO new fields this rung unless a handler needs
  one — if it does, extend EditState with a DEFAULTED field and
  update rung012's EditState tests in place (never reshape dispatch).
- Timeline handlers tl_add_layer / tl_delete_layer / tl_rename_layer /
  tl_set_visible / tl_set_locked / tl_insert_frame /
  tl_insert_keyframe / tl_insert_blank_keyframe / tl_scrub already
  exist from rung012 — this rung WIRES them, it does not re-route.

## Deliverables

- `src/flashx_shell/surface.py`: timeline client script — click
  handlers on timeline cells: layer ops (add/delete/rename inline,
  eye, lock), frame ops (F5-equivalent insert_frame, F6 insert
  keyframe, F7 blank keyframe at the playhead layer), playhead
  click/drag emits tl_scrub(frame). All guarded on webkit presence.
- Playback: JS-side Play/Stop — a Play button element in the
  timeline bar; when playing, a setInterval-style loop (deterministic
  cadence NOT required — document as a proof limit) sends tl_scrub
  for frame = 1..doc_duration, looping; Stop clears the timer. The
  SERVER stays loop-free (v1 playback = client-driven scrub stream).
- `tests/test_timeline_wiring.py`: headless dispatch tests — layer
  op sequences through dispatch (rung007 semantics re-asserted via
  the bridge path); tl_scrub changes EditState-served current frame
  if rung012 modeled it, otherwise scrub is doc-stateless and the
  reply's surface renders the requested frame snapshot (match what
  rung012 actually shipped — read bridge.py first, do not assume);
  playback never mutates the Document (assert doc bytes unchanged
  across a full scrub sweep).

## Stages

1. RED via dispatch-table absence + doc-immutability assertion.
2. GREEN until full suite passes.
3. GOLDEN-MASTER LAW: full-suite single-pass master refresh via the
   docs/E2E_FIXTURE.md recipe (surface bytes change).
4. Receipt under the rung256a heading law.

## Constraints

- Playback mutates NOTHING in the IR — scrub snapshots only.
- No gi outside guarded app.py blocks.
- No .factory/ queue state or config edits.
