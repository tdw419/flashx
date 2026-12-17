# rung004 — editor shell skeleton (render-only)

## Goal

First executable shell of the editor, per the measured decision in
docs/SHELL_PROBE.md: a GTK4 desktop shell hosting the entire editor
surface as HTML/CSS grid + canvas inside WebKit (GTK 6.0 namespace).
Render-only — no interaction wiring yet.

Deliverables:

- `src/flashx_shell/surface.py` (PURE PYTHON, no gi import): emits the
  editor surface HTML — `surface_html(doc) -> str` embedding the
  rung003 canvas bundle. Layout is the probe-measured docked grid:
  columns 64px tools / 1fr stage / 220px panels; rows 140px timeline /
  1fr stage row / 64px properties. Deterministic bytes (same rules as
  the exporters: fixed formatting, no timestamps).
- `src/flashx_shell/app.py`: GTK4 bootstrap — `build_window()` creates
  a Gtk.Application + WebKit WebView loading the surface HTML via
  `load_html`. The gi import MUST be guarded (module import succeeds
  without gi; build_window raises RuntimeError with a clear message if
  gi/WebKit is unavailable). No main-loop call at import time; expose
  `main()` as the entrypoint.
- `tests/test_shell_surface.py`: golden-master tests pinning EXACT
  bytes for (a) surface for an empty document, (b) surface embedding a
  one-shape document's bundle, (c) the five docked regions present
  (tools/stage/panels/timeline/properties grid areas), (d)
  determinism (two emissions byte-equal), (e) app.py imports WITHOUT
  gi present (subprocess: `/usr/bin/python3 -c "import
  flashx_shell.app"` must exit 0 on any python; guard behavior tested
  via importlib probing, not by requiring gi absence).

## Stages

1. RED: add tests/test_shell_surface.py per above (fails: package
   does not exist).
2. GREEN: implement surface.py + app.py until the full suite passes.
3. Receipt: what PASS proves / does not (surface HTML + GTK bootstrap
   only; no live WebKit render in tests — headless suite; no tool
   interaction, no selection, no timeline editing).

## Constraints

- Stdlib-only for surface.py; app.py may import gi (guarded) but tests
  must never require gi or a display.
- The GTK4/WebKit runtime was proven in tools/shell-probe/
  (probe_gtk4.py) with WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1 —
  record that env requirement in the app.py docstring; do not spawn
  GTK in tests.
- Keep the probe's layout numbers authoritative (docs/SHELL_PROBE.md);
  do not invent new dimensions.
- No assets, no reference access (clean-room law binding).
- Do not touch .factory/ queue state or config.
- RED-LEG IDIOM (mandatory): branch the repro on the new package —
      import importlib.util
      HAS_SHELL = importlib.util.find_spec("flashx_shell") is not None
      if not HAS_SHELL:
          def test_shell_red_leg():
              assert False, "flashx_shell not implemented yet (RED leg)"
      else:
          ... golden-master surface tests ...
