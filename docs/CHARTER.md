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
  round-trip tests. Status: LANDED
- Rung R002: deterministic SVG exporter — IR -> SVG with byte-stable
  output; golden-master fixture tests pin exact bytes. Status: LANDED
- Rung R003: HTML5 canvas scene bundle exporter — IR -> deterministic
  JS/HTML bundle; golden-master fixture tests. Status: LANDED
- Rung R004: editor shell skeleton per docs/SHELL_PROBE.md decision —
  stage canvas renders the IR; docked panel layout skeleton (tools left,
  timeline top, right panel column, bottom properties); render-only.
  Status: LANDED
- Rung R005: stage selection grammar — click / shift-click / marquee,
  selection handles, per-type Properties field sets (per UI_SPEC layer 1
  as measured). Status: LANDED
- Rung R006: core drawing tools — selection, rectangle, oval, line,
  pencil (quadratic edges), brush; context-dependent tool options row.
  Status: LANDED
- Rung R007: timeline grammar — layer add/delete/rename/eye/lock, frames,
  keyframes (F5 frame / F6 keyframe / F7 blank keyframe), playhead scrub.
  Status: LANDED
- Rung R008: tween spans — motion and shape tween model in the IR with
  render-time interpolation; timeline span UI. Status: LANDED
- Rung R009: panel wiring — Color Mixer, Color Swatches, Properties
  inspector commit rules (Enter vs focus-out) per UI_SPEC grammar. Status: LANDED
- Rung R010: document save/load (clone's own JSON format) + end-to-end
  fixture golden masters. Status: LANDED

Gray zone (explicit future rungs, not rot): SWF6 emitter over a documented
subset; ActionScript panel; legacy document interop.

## Arc 1 — interactive shell (R011-R016, chartered 2026-12-17)

Semantic review of the R001-R010 landing caught two headless-invisible
layout defects in surface.py (verified against code: grid cell
collision at (3,3) between #props and #panels; #tween-canvas in normal
flow overflowing #stage) — R011 fixes them with a deliberate
golden-master update per docs/E2E_FIXTURE.md. Then live wiring:

- Rung R011: surface layout repair (grid per probe layout: tools col1
  rows 1/4, timeline col2 row1, stage col2 row2, props col2 row3,
  panels col3 rows 1/4; tween-canvas position:absolute) + CLI document
  loading in app.py + golden-master refresh. Status: LANDED
- Rung R012: WebKit6 UserContentManager JS<->Python command/state
  bridge + live re-render loop (receipt: .factory/receipts/rung012.md).
  Status: LANDED
- Rung R013: pixel_page bridge — IR -> pixel_page_spec.json ->
  existing pixel_page_compile.py + glyph_assemble_words -> <name>.rts.png
  (chartered 2026-12-17 from Jericho's rts.png request; Geometry OS
  gains a visual authoring front-end; toolchain is our own code —
  clean-room law untouched). LANDED a95254f (2026-12-18, operator landing
  on Jericho GO while rung012 held tick.lock; smoke .rts.png compiled).
- Rung R014: live stage pointer/keyboard wiring (tool select, draw,
  click/shift/marquee select, handle drag; receipt:
  .factory/receipts/rung014.md). Status: LANDED
- Rung R015: live timeline + playback wiring (F5/F6/F7, scrub,
  play/stop tween loop, layer eye/lock/add/rename; receipt:
  .factory/receipts/rung015.md). Status: LANDED
- Rung R016: live panel commit wiring (Properties, Mixer/Swatches ->
  IR mutation) + Save/Open/Export actions (receipt:
  .factory/receipts/rung016.md). Status: LANDED

## Arc 1.5 & Arc 2 — AI authoring SDK, compiler parity & visual preview (R017-R029)

All rungs below verified against `.factory/receipts/rung017.md` through
`.factory/receipts/rung029.md` (batch `SEMANTIC-REVIEWED` through R029):

- Rung R017: Arc 1.5 dogfood hardening (receipt:
  .factory/receipts/rung017.md). Status: LANDED
- Rung R018: flashx_author.py AI-friendly authoring SDK Tier 1 per
  docs/AUTHOR_SDK_SPEC.md (receipt: .factory/receipts/rung018.md).
  Status: LANDED
- Rung R019: Arc 2 dogfood — zone_manager-style fixture rebuilt through
  flashx_author (receipt: .factory/receipts/rung019.md). Status: LANDED
- Rung R020: Tier 2 nav_bar fixed-slot helper, static-widget default
  action, and flow layout (receipt: .factory/receipts/rung020.md).
  Status: LANDED
- Rung R021: flashx_author check CLI + AUTHOR_SDK_EXAMPLES packaging
  (receipt: .factory/receipts/rung021.md). Status: LANDED
- Rung R022: Author-bounds pre-check hygiene — nav_bar fast-fail vs
  author w/h (receipt: .factory/receipts/rung022.md). Status: LANDED
- Rung R023: Compiler-cap parity — doc-total 32 widgets, POOL_CAP 1024,
  WIN_H=200 visible-window, assembler resolution (receipt:
  .factory/receipts/rung023.md). Status: LANDED
- Rung R024: MAX_CLR=8 cross-page damage-clear gate for 100% compiler
  parity with pixel_page_compile.py (receipt:
  .factory/receipts/rung024.md). Status: LANDED
- Rung R025: flashx_author CLI build (.rts.png one-command wrapper) +
  describe (--json live gate introspection; receipt:
  .factory/receipts/rung025.md). Status: LANDED
- Rung R026: grid() layout helper + Author.budget() capacity report &
  check --budget flag (receipt: .factory/receipts/rung026.md).
  Status: LANDED
- Rung R027: Declarative JSON blueprint loader
  (src/flashx_author_blueprint.py) routed through canonical flashx_author
  gates (receipt: .factory/receipts/rung027.md). Status: LANDED
- Rung R028: Runnable examples/ showcase apps (zone_manager,
  system_monitor, JSON blueprint parity; receipt:
  .factory/receipts/rung028.md). Status: LANDED
- Rung R029: Deterministic ASCII visual layout previewer
  (src/flashx_author_preview.py) + CLI (receipt:
  .factory/receipts/rung029.md). Status: LANDED

## Arc 5 — Hypothesis differential fuzzing & hardening (R030-R034, chartered 2026-12-20; executes first)

Harden the authoring SDK, blueprint loader, IR persistence, and compiler
parity before expanding surface area. All fuzz artifacts stay in OS
temp/scratch (never committed). Execution order: Arc 5 -> Arc 3 -> Arc 4
(Arc 6 Gray Zone stays parked until Arcs 3-5 land).

- Rung R030: Hypothesis differential compiler fuzzer — generate random
  valid flashx_author/blueprint documents and assert byte-stable
  pixel_page_compile.py --verify and --census parity as separate runs
  (scratch/temp only, zero leftover artifacts). Status: LANDED
- Rung R031: Property-based round-trip fuzzing for Document <-> JSON
  persistence and Blueprint <-> Author <-> pixel_page_spec equivalence.
  Status: LANDED
- Rung R032: Property-based determinism & geometry invariants for
  export_svg, export_bundle, and placed_bbox transforms under arbitrary
  layer/keyframe/matrix trees. Status: LANDED
- Rung R033: Gate atomicity & negative-property fuzzer — prove invalid
  widget counts (>32), pool overflow (>1024 B), CLR overflow (>8), OOB
  rects, and disallowed actions fail closed before emitting sidecars.
  Status: LANDED
- Rung R034: Coverage-branch hardening pass (pytest-cov) closing
  untested error and edge paths uncovered across flashx_author,
  flashx_author_blueprint, and flashx_author_preview. Status: LANDED

## Arc 3 — Bidirectional GUI <-> AI bridge (R035-R040, chartered 2026-12-20)

- Rung R035: Decompiler — convert pixel_page_spec.json back into a
  valid flashx_author_blueprint.json with byte-stable re-export parity.
  Status: LANDED
- Rung R036: IR decompiler — extract flashx_author_blueprint.json from a
  flashx_ir.Document so human-edited shell scenes round-trip into AI
  blueprints. Status: LANDED
- Rung R037: Safe-frame overlay (256x200 / 240x200 pixel-page guide) in
  flashx_shell stage renderer with deterministic golden-master coverage.
  Status: LANDED
- Rung R038: Live Author.budget() capacity indicator widget in
  flashx_shell status/properties chrome (widgets/32, pool/1024, clr/8).
  Status: LANDED
- Rung R039: One-click Export -> .rts.png + live ASCII preview hook in
  flashx_shell bridge routed through canonical flashx_author gates.
  Status: LANDED
- Rung R040: End-to-end GUI <-> AI round-trip integration test (edit in
  shell -> blueprint -> Author -> pixel_page_spec -> .rts.png --verify
  and --census separate passes). Status: LANDED

## Arc 4 — Geometry OS .rts.png app catalog (R041-R046, chartered 2026-12-20)

Each catalog app ships Python + JSON blueprint + deterministic ASCII
preview + Author.budget() proof + separate --verify/--census compile
receipt in scratch.

- Rung R041: examples/file_browser (.rts.png read-only directory/file
  inspector tile within 32-widget, 1024 B pool, clr_counts=0 envelope).
  Status: PLANNED
- Rung R042: examples/process_monitor (.rts.png tabbed CPU/tile/box
  monitor aligning with SYSMON_FX wire envelope). Status: PLANNED
- Rung R043: examples/glyph_inspector (.rts.png widget-table & Hilbert
  manifest inspector precursor for self-editing). Status: PLANNED
- Rung R044: examples/network_status (.rts.png read-only loopback
  endpoint & interface monitor). Status: PLANNED
- Rung R045: examples/audio_mixer (.rts.png 4-channel control surface
  within 256x200 click-coordinate envelope). Status: PLANNED
- Rung R046: examples/palette_studio (.rts.png 24-bit RGB swatch &
  contrast previewer exercising RGB emitter forwarding). Status: PLANNED

## Arc 7 — ASCII authoring bridge (R047-R049, chartered 2026-12-22; executes after Arc 4 is LANDED)

AI/human spatial authoring without pixel arithmetic, plus a token-efficient
dogfood control surface. LAWS (binding on every rung of this arc):
- 64x25 grid ONLY (4 px/col x 8 px/row — exact integer lattice into the
  256x200 stage). No 80x24 mode (256/80 = 3.2 non-integer: rounding
  collisions — the exact failure mode this arc eliminates).
- MAILBOX_MAX right-edge trap (pinned from source): widget law is
  x + w <= 255 (flashx_author.py MAILBOX_MAX), and the previewer maps
  x1 = (x+w)*64//256 - 1, so x+w = 255 -> column 62 and column 63 is
  UNREACHABLE by any legal rect. Drawable columns are 0..62 with
  max x+w = 252 (252*64//256 - 1 = 62: exact lossless round-trip).
- ASCII is an authoring skin, never a second validator: every compiled
  artifact routes through from_blueprint() (flashx_author_blueprint.py)
  canonical gates — colors, nav_x_slots, and api:* bindings live in a
  companion JSON metadata block; zero parallel validators.

- Rung R047: src/flashx_ascii_blueprint.py — parse a 64x25 .ascii layout
  (+---+ boxes, [A-Z0-9] action labels, companion JSON metadata header for
  color=[r,g,b]/page names/api bindings) into a blueprint dict routed
  through from_blueprint(). Falsifiable gate: exact lossless round-trip
  property test — compile_ascii then render_page_ascii reproduces the
  input grid for generated layouts (Hypothesis; fuzz artifacts in
  tempfile.TemporaryDirectory(prefix="flashx_fuzz_") only). LOCKED
  INTERFACE for R048: compile_ascii(text) -> Author-ready blueprint dict.
  Deliberately not added: 80x24 mode, multi-grid scaling, pixel-level
  widget label placement (labels render via existing previewer logic).
  Status: PLANNED
- Rung R048: ASCII-first control bridge over any compiled blueprint —
  stdlib http.server: GET /view (render_page_ascii 64x25 with per-widget
  [A-Z0-9] labels for the current page), GET /state (JSON), POST
  /control {"label"} -> whitelisted api:* handler or page flip; unknown
  label MUST return 400 fail-closed; side-effecting actions idempotent
  under retry. LOCKED INTERFACE: consumes compile_ascii() from R047 and
  the blueprint api map; no .factory/ mutations; scratch port binding via
  loopback only. Status: PLANNED
- Rung R049: Verifier count-drift brake — record the `pytest
  --collect-only -q` test count at the LANDED commit in every new
  receipt, and extend check_ticket.py (lane-parameterized, shared
  machinery) to flag a receipt suite count exceeding the landed-commit
  collected count as a receipt-accuracy finding (measured on flashx:
  worktree receipts reported 627/639/619 vs 613 landed). No change to
  RED/GREEN/SUITE gate semantics. Status: PLANNED

## Arc 6 — Gray Zone (PARKED until Arcs 3-5 land)

Parked explicitly per operator governance (do not synthesize rungs until
Arcs 3-5 are LANDED and operator authorizes activation): undo/redo
command stack in flashx_shell, z-order/copy-paste/duplicate tools, SWF6
binary emitter over a documented IR subset, ActionScript panel, legacy
document interop.

Every rung: builder = harness_first two-tier harness (tools/lane_builder.py);
verify = pytest; receipt in .factory/receipts/<rung>.md. Clean-room law is
binding on every builder prompt (see README.md).
