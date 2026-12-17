# rung009 — panel wiring

## Goal

Panel models for the right column and properties bar: Color Mixer,
Color Swatches, Properties inspector — with commit rules per
docs/UI_SPEC.md section 1/§3.5 (Enter vs focus-out commit semantics).
Model + emitted surface; headless-testable.

Deliverables:

- `src/flashx_shell/panels.py` (PURE PYTHON):
  - Color Mixer model: mode dropdown (default "Solid"), R/G/B triplet
    inputs, Alpha %, hex readout — `mixer_state()` default values in
    the era-gray/blue RANGE family (recorded as ranges, never
    brand-identical hex, per UI_SPEC rule); `set_rgb(state, r, g, b)`,
    `set_alpha(state, pct)`, `hex_of(state) -> str` (2-digit hex per
    channel, deterministic).
  - Color Swatches model: `SWATCHES` — a deterministic 8x6 grid of
    web-safe-style colors (grid dimensions fixed in this rung and
    commented; UI_SPEC's count TODO resolves to a documented choice,
    not a capture claim); `swatch_at(row, col)`; click applies to the
    active well (fill or stroke).
  - Properties inspector: builds on rung005 `fields_for`; adds the
    COMMIT RULE model — `commit(state, field, value, key) -> state`
    where key is 'enter' or 'focus-out': Enter commits the edit
    immediately; focus-out commits only if the value CHANGED since
    last commit (Flash behavior: focus-out with no edit is a no-op,
    focus-out after edit commits). Esc reverts (never commits).
    Every commit routes through the IR setters — no invented state.
- `src/flashx_shell/surface.py`: extend the emitted HTML — right
  column renders Color Mixer (mode dropdown, R/G/B numeric inputs,
  Alpha %, hex readout) and Color Swatches (the grid); properties
  region fields become editable inputs wired to the commit rules as
  page-script data (JS mirrors the commit semantics — same rules,
  deterministic emission). Update stale golden masters deliberately.
- `tests/test_panels.py`: golden tests — mixer defaults are ranges
  (assert in-range, not exact brand hex), hex_of formatting, swatch
  grid dimensions + swatch_at, commit rule matrix (enter commits /
  focus-out no-op unchanged / focus-out commits edited / esc reverts),
  determinism of surface bytes.

## Stages

1. RED: add tests/test_panels.py (fails: module does not exist).
2. GREEN: implement panels.py + surface extension until the suite
   passes.
3. Receipt: what PASS proves / does not (models + emitted HTML/JS
   data; no live focus/keyboard event capture in WebKit — wiring is a
   later rung; swatch grid dims are a documented choice, not a
   measurement).

## Constraints

- Era colors are RANGES, never brand-identical hex (UI_SPEC rule) —
  tests assert membership, not equality with vendor values.
- Pure Python model (no gi); determinism laws as prior rungs.
- No assets, no reference access (clean-room law binding).
- Do not touch .factory/ queue state or config.
- RED-LEG IDIOM (mandatory): branch the repro on the new module —
      import importlib.util
      HAS_PN = importlib.util.find_spec("flashx_shell.panels") is not None
      if not HAS_PN:
          def test_panels_red_leg():
              assert False, "flashx_shell.panels not implemented yet (RED leg)"
      else:
          ... mixer/swatch/commit tests ...
