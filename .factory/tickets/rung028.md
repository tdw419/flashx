# rung028 — Runnable `examples/` showcase apps + verification suite

Grounded in rung018–rung027. Gives humans and AI agents clean,
real-world reference apps authored at the canonical `Author(255, 200)`
visible window using fixed non-jumping nav bars, flow/grid layout,
static defaults, full RGB color palettes, and declarative JSON
blueprints — all continuously verified by pytest.

## Deliverable

1. **`examples/zone_manager.py`** — canonical 3-page (`STATUS`,
   `ZONES`, `LOG`) app at `Author(255, 200)`:
   - Module-level `build() -> Author` compatible with
     `python3 -m flashx_author check examples/zone_manager.py`.
   - Fixed non-jumping nav bar (`STATUS=8, ZONES=34, LOG=60`),
     `row()` panels, visible `footer_band(16)` (y=184..200), static
     `action=None` defaults, full RGB color palette, `clear_rect_counts()
     == [0, 0, 0]`, <= 32 widgets total, <= 1024 pool bytes.
2. **`examples/system_monitor.py`** — 2-page (`CPU`, `MEM`) dashboard
   at `Author(255, 200)`:
   - Module-level `build() -> Author` exercising `nav_bar()`,
     `grid()` (2x2 metric cards), `footer_band(16)`, `api:` endpoints,
     and full RGB color palette.
3. **`examples/zone_manager_blueprint.json`** — declarative JSON
   blueprint representing the same canonical 3-page fixed-slot
   `zone_manager` layout, loadable via
   `python3 -m flashx_author_blueprint check examples/zone_manager_blueprint.json`.
   Its emitted spec JSON MUST be byte-identical to
   `examples/zone_manager.py`'s emitted spec JSON (proving Python SDK
   and JSON blueprint parity on a real multi-page app).
4. **`tests/test_examples_apps.py`** — skip-free hermetic test suite
   discovering and validating every example under `examples/`.

## Laws (hard)

- Pure SDK authoring only (`flashx_author` / `flashx_author_blueprint`);
  zero hand-built IR, zero bypassed gates.
- Do NOT alter `tests/_fixtures/rung019_zone_manager_golden.json` or
  any existing test file.
- Clean-room; no .factory edits; stdlib only.
- RED-LEG IDIOM (lane rule [10]): check presence of
  `examples/zone_manager.py`, `examples/system_monitor.py`, and
  `examples/zone_manager_blueprint.json` at collection time and expose
  an explicit `assert False` RED leg if any is missing (pytest rc=1,
  never rc=2).

## Tests (RED first, skip-free, hermetic)

- Every `.py` file under `examples/` passes `flashx_author.check()`
  with exit 0 (`OK <pages>/<widgets>`), produces byte-identical spec
  output across two runs, and stays strictly within `Author.budget()`
  (`widgets.used <= 32`, `pool_bytes.used <= 1024`,
  `max(clear_rects_per_page) <= 8`, every widget `y + h <= 200`).
- Every `.json` file under `examples/` passes
  `flashx_author_blueprint.check_blueprint()` with exit 0.
- Parity proof: `examples/zone_manager_blueprint.json` emits
  byte-identical spec JSON to `examples/zone_manager.py`.
- Fixed-slot proof: in `examples/zone_manager.py`, each tab label
  (`STATUS`, `ZONES`, `LOG`) keeps the exact same `x` coordinate on
  all 3 pages (`len(xs) == 1` per label).
