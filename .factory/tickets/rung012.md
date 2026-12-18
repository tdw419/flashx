# rung012 — WebKit JS<->Python bridge + live re-render loop

## Goal

The command/state bridge that makes the shell interactive: the page
sends commands, Python mutates the IR and re-renders. Protocol and
dispatch are PURE PYTHON (headless-testable); app.py wires them to
WebKit6 UserContentManager (guarded gi).

Deliverables:

- `src/flashx_shell/bridge.py` (PURE PYTHON, no gi):
  - Wire format: one JSON object per message:
    `{"cmd": <name>, "args": {...}, "seq": <int>}` — decode(raw) ->
    Command (unknown cmd / bad args -> named BridgeError with the
    offending name; malformed JSON -> BridgeError). encode_reply(doc,
    surface, seq) -> JSON envelope `{"seq", "state": doc-json,
    "surface": <new html>}`.
  - Dispatch table over the existing model modules — handlers take
    (doc, args) and return (doc', changed: bool):
    tool_select(name) [rung006 TOOLS], select_click(x, y, shift),
    select_marquee(x0, y0, x1, y1) [rung005 selection], prop_commit(
    field, value, key) [rung005/009 commit rules], tl_add_layer /
    tl_delete_layer / tl_rename_layer / tl_set_visible / tl_set_locked,
    tl_insert_frame / tl_insert_keyframe / tl_insert_blank_keyframe /
    tl_scrub [rung007 timeline], mixer_set_rgb / mixer_set_alpha /
    swatch_pick [rung009 panels], doc_save(path) / doc_load(path)
    [rung010 persistence].
    Handlers route ONLY through public model APIs (same law as
    rung007).
  - `dispatch(doc, command) -> (doc', changed, reply)` — the loop
    body; unknown/bad commands leave doc UNCHANGED and return an
    error reply (page keeps running).
- `src/flashx_shell/app.py` (guarded gi): register a
  UserContentManager script message handler ("flashx") whose callback
  decodes -> dispatches -> on changed, re-emits the full surface via
  `surface_html(doc)` and `webview.load_html(...)` (simplest correct
  re-render for v1; full-document reload, no incremental DOM). Inject
  a UserScript defining `window.sendCommand(cmd, args)` (seq counter,
  window.webkit.messageHandlers.flashx.postMessage) with a guard so a
  non-WebKit context degrades to a no-op logger.
- `src/flashx_shell/surface.py`: emit the bridge client script inside
  the surface (`sendCommand` wrapper + webkit-presence guard), and
  attach data- attributes the client reads (tool buttons, swatches,
  timeline cells already carry data). Byte-determinism as prior rungs.
- `tests/test_bridge.py`: golden tests — decode/encode round trips,
  BridgeError classes for unknown cmd/bad args/malformed JSON,
  dispatch table coverage (every handler mutates the IR as its model
  module dictates, on a fixed fixture doc), unknown-command
  no-mutation invariant, error reply shape, app.py import without gi,
  surface contains the guarded client script.

## Stages

1. RED: add tests/test_bridge.py (fails: module does not exist).
2. GREEN: implement bridge.py + app.py wiring + surface client until
   the suite passes.
3. Receipt: what PASS proves / does not (protocol + dispatch +
   emitted client; no LIVE WebKit round-trip in tests — the live
   loop is proven in the Arc-2 dogfood pass; re-render is
   full-reload, not incremental).

## Constraints

- bridge.py and the surface client are pure emission/logic (no gi);
  app.py's gi usage stays guarded (import-without-gi law from
  rung004 holds).
- Every handler validates args (types/ranges) before touching the
  IR; a handler that raises must leave doc unchanged.
- No assets, no reference access (clean-room law binding).
- Do not touch .factory/ queue state or config.
- RED-LEG IDIOM (mandatory): branch the repro on the new module —
      import importlib.util
      HAS_BR = importlib.util.find_spec("flashx_shell.bridge") is not None
      if not HAS_BR:
          def test_bridge_red_leg():
              assert False, "flashx_shell.bridge not implemented yet (RED leg)"
      else:
          ... protocol + dispatch tests ...

- SELECTION/EDIT-STATE CONTRACT (rung012 measured — attempts failed on
  exactly this): selection and active-tool are EDIT STATE, not IR
  state. Model them as a small dataclass `EditState(active_tool:
  str = "selection", selected: list = <empty>)` living OUTSIDE the
  Document (the IR never stores selection). dispatch signature:
  `dispatch(doc, command, state) -> (doc', state', changed, reply)`.
  Selection handlers MUST DELEGATE to rung005's flashx_shell.selection
  (Selection(doc).click / shift semantics / marquee) — instance
  identity is the (layer_index, depth) tuple, first-selected order —
  NEVER re-implement hit testing or a parallel identity scheme.
  surface_args(doc, state)["selection"] exposes the selected tuples
  as-is (list of [layer_index, depth] pairs in JSON) or null when
  empty. Re-implementing selection inside bridge.py is the defect
  class this rung already burned 3 attempts on — delegate, do not
  duplicate.

- CHANGED-FLAG + EDGE SEMANTICS (rung012 measured — tick 22/23 both
  died on these exact cases; implement verbatim):
  select_click(x, y, shift):
    shift=false -> Selection.click: topmost hit becomes the sole
      selection; clicking EMPTY AREA clears to []. changed=True iff
      the selected list differs after vs before. So: click empty area
      with [] already selected -> changed=False (the noop case the
      repro asserts); click empty area with [X] selected -> clears,
      changed=True.
    shift=true -> Selection.shift_click: toggle hit membership,
      PRESERVING first-selected order (append on add; remove keeps
      the remaining items' relative order). changed=True iff
      membership actually changed; shift-click on EMPTY AREA toggles
      nothing -> changed=False.
  select_marquee -> Selection.marquee: every bbox-intersecting
    instance in STAGE ORDER (not click order); changed=True iff the
    selected list differs.
  For MUTATING handlers (tools, timeline, props): changed=True iff
  the Document changed. For selection-only handlers: changed iff the
  EDIT STATE changed. encode_reply carries changed verbatim.
  Do NOT return changed=True unconditionally — the repro's
  no-op tests assert exactly this distinction.

- REPLY ENVELOPE CONTRACT (rung012 measured — tick 24 died on this;
  the spec is now FROZEN, tests AND implementation must match it):
  dispatch(doc, command, state) -> (doc', state', changed, reply)
  where reply is a JSON STRING (deterministic bytes). Tests MUST
  parse it (json.loads) before indexing — indexing the raw string
  raises TypeError and is a test bug, not an implementation bug.
  SUCCESS envelope: {"seq": int, "changed": bool,
    "state": <doc-json dict>, "surface": <html str>}.
  ERROR envelope (unknown command / bad args / handler crash — the
  no-mutation invariant): {"seq": int, "changed": false,
    "surface": null, "error": {"cmd": <command name>,
    "message": <human-readable>}}. "state" is ABSENT from error
    replies (never emit a stale doc state alongside an error).
  encode_reply(doc, surface, seq, changed=True) -> JSON string,
  same envelope shape; decode/encode round trips preserve seq.
  This contract supersedes every earlier draft in prior attempt
  repros (attempt 0 wanted surface absent on errors; FROZEN shape
  says surface=null present). Implementation and repro must both
  emit/expect exactly this — no further re-speccing.

- CLIENT-SCRIPT EXPORT NAME (rung012 measured — three consecutive park
  trips on this): surface.py exports `BRIDGE_CLIENT_JS` (exact name,
  NO leading underscore). The repro must import exactly that. A repro
  importing a nonexistent name (e.g. `_BRIDGE_CLIENT_JS`) is a
  collection error (rc=2), which the RED gate refuses — the repro
  yields rc=1 (assertion failure) or GREEN, nothing else. Before
  finalizing the repro, check every `from flashx_shell.surface import
  ...` name exists: BRIDGE_CLIENT_JS, surface_html.

- SURFACE GOLDEN WHACK-A-MOLE (rung012 measured): surface.py bytes are
  pinned in EIGHT test files (test_e2e_golden.py via _GOLDEN_SURFACE_SHA,
  test_shell_surface.py, test_panels.py, test_selection.py,
  test_surface_layout.py, test_timeline.py, test_tools.py,
  test_tween.py). Fixing ONE master surfaces the next failure and the
  attempt budget dies at 96-97/97 green. STRATEGY (mandatory): after
  implementing, run the FULL suite ONCE, collect every failing
  surface-master test, and update ALL stale masters in ONE pass using
  the docs/E2E_FIXTURE.md recipe, each with a rung012 comment — do not
  fix masters one retry at a time.
