# rung014 — live stage pointer/keyboard wiring

## Goal

The stage becomes drawable: pointer events on the stage canvas drive
rung006 tool constructors and rung005 selection through the rung012
bridge, with live re-render after every mutation.

## Contract source (rung012 — do not reshape)

- `flashx_shell.bridge.dispatch(doc, command, state) ->
  (doc', state', changed, reply)` — the ONLY mutation path.
- EditState (active_tool, selected) lives OUTSIDE the Document;
  selection handlers DELEGATE to rung005's flashx_shell.selection
  (identity = (layer_index, depth) tuples, first-selected order).
- v1 re-render = full-surface reload via encode_reply.

## Deliverables

- `src/flashx_shell/surface.py`: stage client script additions —
  pointerdown/move/up on #stage mapped to stage coordinates, sent as
  bridge commands. Drawing tools (rectangle/oval/line/pencil/brush)
  emit tool_drag_begin / tool_drag_update / tool_drag_end
  [rung006 begin_drag/update_drag/end_drag]; the selection tool emits
  select_click(x, y, shift) / select_marquee(x0, y0, x1, y1) [rung005].
  Client script remains guarded on webkit presence (headless-safe).
- `src/flashx_shell/app.py`: UserContentManager wiring for the new
  commands (guarded gi; already proven shape from rung012).
- bridge.py dispatch additions: tool_drag_begin / tool_drag_update /
  tool_drag_end routed to rung006; keyboard commands — key_delete
  (remove selected instances via IR removal), key_escape (clear
  selection). Unknown tool names in tool_drag_* -> BridgeError.
- `tests/test_pointer_wiring.py`: headless dispatch tests — drag
  sequence on each tool produces the expected PlacedInstance (bbox and
  outline points from rung006 constructors); select_click/marquee
  via EditState delegation; key_delete with empty selection is a
  no-op (changed=False); unknown command invariants unchanged.

## Stages

1. RED: new module-level tests fail on HEAD (find_spec branch on
   the new test file's module import — export shapes already exist,
   so RED is via the new command names being absent from the
   dispatch table: assert "tool_drag_begin" in DISPATCH raises on
   HEAD by table absence).
2. GREEN: implement until full suite passes.
3. GOLDEN-MASTER LAW (rung012 measured): surface bytes WILL change
   (client script grows) — run the FULL suite ONCE, collect every
   failing surface-master test, refresh ALL stale masters in ONE
   pass using the docs/E2E_FIXTURE.md recipe with rung014 comments.
   Never fix one master per attempt.
4. Receipt under the rung256a heading law.

## Constraints

- No gi imports outside guarded app.py blocks; bridge and client
  script logic headless-testable.
- Pointer math: stage coords only (no scroll/DPI compensation in v1;
  note as a proof limit).
- No .factory/ queue state or config edits.
