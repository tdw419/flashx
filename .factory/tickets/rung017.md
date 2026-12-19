# rung017 — Arc 1.5 dogfood hardening (live-shell blockers + export split-brain)

## Goal

Make the shell actually usable at a desk: a live WebKit shell that wires
its bridge, drawn shapes that survive export to .rts.png, and input
hygiene — landing right before the Arc 2 dogfood pass. Source: semantic
review relay 2026-12-19 (all six items verified against landed code).

## Deliverables

1. CRITICAL — build_window() never calls wire_bridge() (app.py): on_activate
   creates the WebView and load_html()s but never wires the bridge; the
   launched shell is render-only. Call wire_bridge(view, ctx) in build_window.
2. CRITICAL — wire_bridge() uses nonexistent WebKit 6.0 / JSC 6.0 APIs
   (verified live against /usr/bin/python3):
   - `WebKit.UserContentInjectTopFrame` / `WebKit.UserScriptInjectDocumentStart`
     do not exist → use `WebKit.UserContentInjectedFrames.TOP_FRAME` and
     `WebKit.UserScriptInjectionTime.START`.
   - `WebKit.UserScript.new` takes 5 args (source, injected_frames,
     injection_time, allow_list, block_list).
   - `UserContentManager.add_script(script)` takes 1 arg.
   - `JavaScriptCore.Value` has `.to_string()`, not `.get_str()` (the
     get_str fallback currently stringifies the Value object → malformed
     JSON on every message).
   Add a REAL WebKit6 smoke test (X11/headless xvfb, skip-free: two-branch
   conditional with assertions in both worlds).
3. CRITICAL (dogfood split-brain) — drawn shapes never reach
   export_pixel_page_spec(): _register_drag_result (bridge.py:257) puts the
   shape in doc.scene.library + the instance in layer.slots, while
   export_pixel_page.py reads playhead_scrub → layer.timeline.keyframes.
   Fix the model path so a drawn instance renders in #stage-frame AND
   exports to pixel_page_spec.json / .rts.png. Decide slots-vs-keyframes
   ownership once (likely: registration also appends the placement to the
   layer's current keyframe, matching the rung013 smoke contract); update
   rung005/006 selection semantics tests in place if identity changes.
4. MEDIUM — keydown capture hygiene: the global document keydown handler
   fires key_delete / key_escape while typing in <input>/<select> fields —
   suppress when the event target is an editable field.
5. MEDIUM — #stage-frame pointer-events: surface.py:809 sets
   pointer-events:none on some element but #stage-frame still swallows
   pointer events outside #tween-canvas's pixel rect — verify which element
   and fix so stage gestures reach #stage.
6. Hygiene (rung013): export_pixel_page.py `_DEFAULT_GLYPH_REPO` is an
   absolute home path (methodology §8 drift) — resolve via env override
   with a repo-relative default; `_parse_widget_name` should explicitly
   enforce parts[1].isascii().

## Stages

1. RED: dispatch-level tests for the slots→keyframes fix (item 3) fail on
   HEAD; the WebKit smoke test asserts API shapes (two-branch).
2. GREEN: full suite passes; golden masters refreshed one-pass against
   real bytes (E2E_FIXTURE recipe) if surface bytes change.
3. Receipt under the rung256a heading law, proof-limits section required
   (what is NOT proven: real desk-level interaction).
