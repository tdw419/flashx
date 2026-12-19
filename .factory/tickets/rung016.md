# rung016 — live panel commit wiring + Save/Open/Export actions

## Goal

Properties and Color Mixer/Swatches commit into the IR through the
rung012 bridge, and the shell gets working Save / Open / Export-SVG
actions — completing Arc 1 (the shell is fully interactive).

## Contract source (rung012 — do not reshape)

- dispatch(doc, command, state) -> (doc', state', changed, reply);
  EditState may gain `active_well: str = "fill"` as a DEFAULTED
  field (mixer/swatch commits target fill or stroke well — rung009
  commit rules); update rung012 EditState tests in place.
- prop_commit / mixer_set_rgb / mixer_set_alpha / swatch_pick /
  doc_save / doc_load handlers exist from rung012 — WIRE, do not
  re-route. Commit rules come from rung009 (Enter commits,
  focus-out commits only on edit, Esc reverts).

## Deliverables

### Amendment (2026-12-19, semantic-review relay — items #4 and #6 folded in)

- Tool button wiring: STAGE_WIRING_JS reads `#tools .tool.active` but no
  click listeners exist on `#tools button.tool` — attach them so tool
  buttons emit `tool_select` (switching off selection must be possible
  from the live UI).
- Properties selection wiring: surface_html hardcodes
  `fields_for(None, doc)` (surface.py:963) even when selection is
  non-empty — when EditState.selected is non-empty, Properties must
  switch to `fields_for(PlacedInstance, doc)` for the selected instance.
- `fields_for(PlacedInstance, doc)` gains a `name` field (the
  PlacedInstance.name from rung013) so prefix__TEXT__action widgets can
  be authored from the shell UI.

### Original deliverables


- `src/flashx_shell/surface.py`: Properties + Mixer/Swatches client
  script — field edits emit prop_commit(field, value, key); mixer
  RGB/alpha sliders and hex emit mixer_set_rgb / mixer_set_alpha;
  swatch clicks emit swatch_pick with EditState.active_well; a
  fill/stroke well toggle sets active_well via a well_select
  command. Guarded on webkit presence.
- Menu/file actions: doc_save(path) / doc_load(path) wired to a
  toolbar or menu element (v1: fixed default document path, no file
  picker — document as proof limit; a picker needs a native dialog,
  out of headless scope). export_svg command emits doc_save-equivalent
  persistence for SVG: new bridge handler export_svg(path) calling
  rung002 export_svg on the CURRENT doc (byte-deterministic law
  inherited).
- `tests/test_panel_wiring.py`: headless dispatch tests — commit
  rule matrix through the bridge (Enter/edit-focus-out/Esc paths
  from rung009, re-asserted via dispatch); swatch_pick applies to
  the active well; well_select round-trip; export_svg produces the
  same bytes as export_svg.py directly; Save->Load byte round-trip
  through the bridge (rung010 law).

## Stages

1. RED via dispatch-table absence + export_svg-handler absence.
2. GREEN until full suite passes.
3. GOLDEN-MASTER LAW: full-suite single-pass master refresh via the
   docs/E2E_FIXTURE.md recipe (surface bytes change).
4. Receipt under the rung256a heading law.

## Constraints

- No gi outside guarded app.py blocks; no native file dialogs.
- Panel commits route ONLY through public model APIs (rung007 law).
- No .factory/ queue state or config edits.

## Lane tooling amendment (2026-12-19)
- Turn budget is 45 (leg exports HFS_BUILDER_MAX_TURNS=45); plan the work
  to fit — implement panels/save/open/export first, masters LAST.
- Golden masters are NEVER hand-invented. After the implementation passes
  its own smoke check, run:
      /usr/bin/python3 tools/refresh_goldens.py
  It regenerates _GOLDEN_SURFACE_SHA (test_e2e_golden.py) and the segment
  constants (test_shell_surface.py) from real post-implementation bytes
  and refuses loudly if a segment boundary moved. If it refuses, adjust
  the implementation so the boundary text is stable, then re-run.
- Never edit queue/.factory state (existing law stands).
