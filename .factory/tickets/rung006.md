# rung006 — core drawing tools

## Goal

The tool model for the drawing toolbar, per docs/UI_SPEC.md (Tools
panel: selection, rectangle, oval, line, pencil, brush) — the MODEL
and emitted-surface wiring, headless-testable.

Deliverables:

- `src/flashx_shell/tools.py` (PURE PYTHON): tool registry + shape
  construction from drag gestures:
  - `TOOLS` ordered tuple: selection, rectangle, oval, line, pencil,
    brush (matching the reference Tools panel section order).
  - `begin_drag(tool, x0, y0)` / `update_drag(state, x1, y1)` /
    `end_drag(state) -> PlacedInstance` constructors:
    - rectangle: Shape outline = 4 line edges of the rect (or two
      quadratic-free edges + closes) with current fill/stroke defaults.
    - oval: quadratic-approx circle (the IR has ONLY QuadraticEdge —
      approximate the ellipse with 4 quadratic Bezier arcs, Kappa-style
      control points; deterministic formula, no floats from math libs
      beyond stdlib).
    - line: single edge from (x0,y0) to (x1,y1).
    - pencil: polyline of edges through sampled points (min segment
      length threshold to keep determinism).
    - brush: like pencil but variable width -> stroke width from drag
      speed bucket (deterministic bucketing, 3 buckets).
  - Tool options row model: per-tool option list (e.g. oval/rect ->
    fill+stroke toggles; pencil/brush -> width), exposed as
    `options_for(tool) -> [(name, kind, default)]`.
- `src/flashx_shell/surface.py`: extend the emitted HTML — tools
  region lists TOOLS in order with the active tool marked; options
  region renders `options_for(active_tool)`. Byte-determinism as
  before; update rung004/005 golden masters deliberately if bytes
  change (one place, commented).
- `tests/test_tools.py`: construction geometry tests (rect edges,
  oval 4-arc approximation stays within tolerance of the true ellipse,
  line endpoints, pencil min-segment, brush buckets), options_for
  per tool, TOOLS order, determinism of surface bytes.

## Stages

1. RED: add tests/test_tools.py (fails: module does not exist).
2. GREEN: implement tools.py + surface extension until the suite
   passes.
3. Receipt: what PASS proves / does not (model + emitted HTML only;
   no pointer-event wiring in WebKit; no live drawing interaction).

## Constraints

- Pure Python model (no gi); stdlib math only; all geometry
  deterministic (no random, no time).
- Oval approximation MUST use QuadraticEdge only (IR law) — record the
  kappa/control formula in a comment with its tolerance.
- No assets, no reference access (clean-room law binding).
- Do not touch .factory/ queue state or config.
- RED-LEG IDIOM (mandatory): branch the repro on the new module —
      import importlib.util
      HAS_TOOLS = importlib.util.find_spec("flashx_shell.tools") is not None
      if not HAS_TOOLS:
          def test_tools_red_leg():
              assert False, "flashx_shell.tools not implemented yet (RED leg)"
      else:
          ... geometry + options tests ...
