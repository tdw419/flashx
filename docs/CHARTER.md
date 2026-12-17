# flashx lane charter

Clean-room clone of the Macromedia Flash MX authoring environment. All
behavior comes from docs/UI_SPEC.md; the reference is a non-dependency and
MUST NOT be sought by any builder. Build order: grammar first, chrome
last; every rung lands RED->GREEN->receipt.

Ladder (digest watches `- Rung` status lines in this file):

- Rung R001: internal IR document model — flashx_ir package: Document,
  Layer (display-list depth slots), LibrarySymbol with nested Timeline,
  Keyframe/TweenSpan, QuadraticEdge (quadratic Bezier edges, native to
  SVG Q / canvas quadraticCurveTo and SWF CurvedEdgeRecord); JSON
  round-trip tests. Status: QUEUED
- Rung R002: deterministic SVG exporter — IR -> SVG with byte-stable
  output; golden-master fixture tests pin exact bytes. Status: QUEUED
- Rung R003: HTML5 canvas scene bundle exporter — IR -> deterministic
  JS/HTML bundle; golden-master fixture tests. Status: QUEUED
- Rung R004: editor shell skeleton per docs/SHELL_PROBE.md decision —
  stage canvas renders the IR; docked panel layout skeleton (tools left,
  timeline top, right panel column, bottom properties); render-only.
  Status: QUEUED
- Rung R005: stage selection grammar — click / shift-click / marquee,
  selection handles, per-type Properties field sets (per UI_SPEC layer 1
  as measured). Status: QUEUED
- Rung R006: core drawing tools — selection, rectangle, oval, line,
  pencil (quadratic edges), brush; context-dependent tool options row.
  Status: QUEUED
- Rung R007: timeline grammar — layer add/delete/rename/eye/lock, frames,
  keyframes (F5 frame / F6 keyframe / F7 blank keyframe), playhead scrub.
  Status: QUEUED
- Rung R008: tween spans — motion and shape tween model in the IR with
  render-time interpolation; timeline span UI. Status: QUEUED
- Rung R009: panel wiring — Color Mixer, Color Swatches, Properties
  inspector commit rules (Enter vs focus-out) per UI_SPEC grammar. Status: QUEUED
- Rung R010: document save/load (clone's own JSON format) + end-to-end
  fixture golden masters. Status: QUEUED

Gray zone (explicit future rungs, not rot): SWF6 emitter over a documented
subset; ActionScript panel; legacy document interop.

Every rung: builder = harness_first two-tier harness (tools/lane_builder.py);
verify = pytest; receipt in .factory/receipts/<rung>.md. Clean-room law is
binding on every builder prompt (see README.md).
