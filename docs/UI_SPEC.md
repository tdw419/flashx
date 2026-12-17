# UI_SPEC — flashx behavioral spec

Behavioral distillation only: measurements and rules, no copied text or
graphics. Palette values appear only as sampled ranges (diverged family).
Every entry names its capture source.

## Provenance

- Capture session: 2026-12-17, observation context (operator session).
- Reference state: fresh install, first launch, default empty document.
- Environment: Wine, virtual desktop 1200x800 logical (2x scale; captures
  2560x1600), file `flash_startup` in scratch.
- Method: scripted window activation + region OCR (tesseract, preprocessed)
  because the vision backend was down this session.

## 0. Window & layout map (layer 4 measurement — geometry first draft)

Main window is a single top-level frame. Regions, left-to-right / top-to-
bottom (logical px, measured at 2x then divided):

- TITLE BAR: document name in the form `<DocName> - [Untitled-1]` style;
  clone diverges on branding.
- MENU BAR: 9 menus, ordered: File, Edit, View, Insert, Modify, Text,
  Control, Window, Help. Captured via menubar_clean OCR — full taxonomy
  CONFIRMED.
- TOOLS PANEL: left edge, full-height column, ~5.5% of window width.
  Sections top-to-bottom: Tools, View, Colors, Options (section labels
  captured). Tool buttons are grid-arranged icons; exact tool roster is a
  TODO (options row is context-dependent — see grammar TODO).
- TIMELINE: top band spanning from right of the tools panel to ~68%
  window width. Contains: frame ruler numbered every 5 frames, layer
  stack ("Layer 1" on fresh doc), per-layer eye/lock columns, "Scene 1"
  scene marker, left-side layer header block. Playhead present.
- STAGE: center workspace. Default document (captured from Properties):
  550x400 pixels, background swatch, 12 fps, publish target Flash
  Player 6. Document name "Untitled-1" on fresh launch.
- RIGHT PANEL COLUMN: docked stack, top-to-bottom (titles OCR-confirmed):
  Color Mixer, Color Swatches, Components, Answers.
- BOTTOM PANEL: Properties inspector (context-sensitive), full width of
  timeline+stage span.

## 1. Panel field sets (layer 2, first measurements)

- Color Mixer (fresh doc): fill/stroke color wells, mode dropdown = 
  "Solid", RGB triplet inputs (R/G/B), Alpha %, hex readout. Default
  sampled color values live in the era-gray/blue RANGE family — recorded
  as range, never brand-identical hex. (Rule: clone records DEFAULT
  document behavior, not the vendor's palette identity.)
- Color Swatches: grid of small color cells below a bar; cell grid
  dimensions TODO (count on capture pass 2).
- Components panel: header "Flash UI Components" equivalent = clone's
  own component set name (diverged). Items observed (first four, OCR):
  CheckBox, ComboBox, ListBox, PushButton — roster TODO (scroll capture).
- Answers panel: era marketing links ("Learning...", "What's New",
  Readme, Tutorials). SCOPE: OUT — era dead weight, replaced by a plain
  "Welcome" stub panel at most.
- Properties (empty doc / no selection): Document Size WxH, Background
  color well, Frame Rate fps, document title row, Publish target row.
  Selection-dependent field sets TODO per grammar captures.

## 2. Menu taxonomy (layer 1 — names only this pass)

File | Edit | View | Insert | Modify | Text | Control | Window | Help

Item-level taxonomies, access keys, and shortcuts: TODO — requires
scripted per-menu dropdown captures (open each menu, OCR the dropdown,
close). That pass also yields panel rosters via the Window menu (it lists
every panel — authoritative taxonomy).

## 3. Interaction grammar (layer 1 — the 90%)

TODO. Next capture passes, in priority order:
1. Menu dropdown captures (all 9 menus) -> menu taxonomy + shortcuts.
2. Tool selection grammar: click tool -> cursor change, Options section
   swaps content per tool.
3. Timeline grammar: click frame / layer; keyframe insert (F6), frame
   insert (F5), blank keyframe (F7) — capture ruler/stage response.
4. Stage grammar: draw a shape with each core tool; capture selection
   handles, Properties field set per selection type.
5. Properties commit rules: type in a field, Enter vs focus-out.

## 4. Scope filter (layer 0 decision record)

- IN: tools panel + core drawing tools, timeline (layers, frames,
  keyframes, tween model), stage, library/symbols, Properties inspector,
  Color panels, document settings, Save/Open of the clone's own document
  format.
- OUT: Answers panel (era marketing), Flash Player 6 publish target
  (clone exports a modern format — decision pending, see §6), Lessons/
  Tutorials samples, era file-format interop EXCEPT round-trip reading of
  real legacy documents where feasible (gray zone, scheduled as explicit
  rung if attempted).
- GRAY ZONE: ActionScript-era script panel (engine exists nowhere yet —
  schedule as explicit future rung or cut; decide at scope pass 2).

## 5. Response rules for edge behavior

TODO (capture invalid inputs: document size 0, negative fps, empty layer
rename, etc.)

## 6. Decisions (recorded)

- OUTPUT FORMAT (DECIDED 2026-12-17, confirmed via second-model review):
  core rungs emit a MODERN OPEN FORMAT — deterministic SVG / HTML5-canvas
  scene bundle; SWF6 emission is scheduled as an explicit LATER rung over
  a documented subset. Rationale: bit-level SWF6 struct packing (RECT,
  MATRIX, CXFORM, edge-fill tables, CWS zlib) would eat the early rungs
  before the timeline/merge-drawing/Properties grammar exists.
- INTERNAL IR REQUIREMENT (from the same review, adopted): the canonical
  document model aligns with Flash authoring semantics from day one —
  quadratic Bezier edges (native to both SWF CurvedEdgeRecord and SVG Q /
  Canvas quadraticCurveTo), display-list depth slots, library symbols
  with nested timelines, keyframe/tween spans. Consequence: core export
  (IR -> SVG/Canvas) is trivially byte-diffable, and the future SWF6 rung
  (IR -> DefineShape/DefineSprite/PlaceObject2/ShowFrame tag stream) is a
  pure backend emitter pass, not an editor rewrite.
- SHELL/STACK: decided by a 1-hour probe (WebKitGTK vs native toolkit)
  run by an isolated implementation context; decision note lands in
  docs/ before feature rungs.

## 7. Divergence rules (trade dress, documented per methodology §7)

- Palette: era-gray family, sampled RANGES only; no brand-identical hex.
- Name: flashx. Splash: original design, era aesthetic. Icons: original
  artwork matching era icon grammar (bevel, 16px grid) without copying.
- Panel title styling: gradient title bars and disclosure triangles are
  FUNCTIONAL ergonomics — cloned freely.
