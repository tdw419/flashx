# rung030 — Arc 5 / R030: Hypothesis differential compiler fuzzer (`src/flashx_diff_fuzz.py`)

First auto-seeded rung from **Arc 5** (`docs/CHARTER.md`, `- Rung R030`)
hardening the `flashx_author` SDK, JSON blueprint loader, and
`pixel_page_compile.py` parity before expanding surface area in Arcs 3–4.

## Read first (traceability & pinned receipts)

- `docs/CHARTER.md` — Arc 5 (`R030`), execution order `Arc 5 -> Arc 3 -> Arc 4`
  (Arc 6 Gray Zone stays PARKED).
- `docs/AUTHOR_SDK_SPEC.md` — canonical `flashx_author` contracts.
- `.factory/receipts/rung023.md`, `.factory/receipts/rung024.md`,
  `.factory/receipts/rung025.md`, `.factory/receipts/rung027.md`,
  `.factory/receipts/rung029.md` — landed compiler-cap parity (`MAX_WIDGETS=32`,
  `POOL_CAP=1024`, `WIN_H=200`, `MAX_CLR=8`), `build_rts`, `from_blueprint`,
  and `flashx_author_preview`.
- Verified fuzz environment (pinned 2026-12-20): `~/.local/bin/pytest`
  under `/usr/bin/python3` (`pytest 8.3.5`, `hypothesis 6.151.11`,
  `pytest-cov 7.0.0`; live `@given(st.integers())` smoke test passed in 1.83s).

## Existing Tech & Prior Art (reuse landed modules)

- Reuses landed `src/flashx_author.py` (`Author`, `AuthorError`, `WIN_W`,
  `WIN_H`, `MAILBOX_MAX`, `MAX_WIDGETS_DOC_TOTAL`, `MAX_ACTIONS`,
  `MAX_API_ENDPOINTS`, `POOL_CAP`, `MAX_CLR`, `build_rts`).
- Reuses landed `src/flashx_author_blueprint.py` (`from_blueprint`,
  `BlueprintError`), `src/flashx_author_preview.py` (`render_spec_ascii`),
  and `src/flashx_ir/export_pixel_page.py` (`export_pixel_page_spec`,
  `write_spec`, `compile_rts`).
- Reuses `hypothesis` (`6.151.11`, already installed in the lane's verify
  Python) rather than writing a custom random generator.

## Scope

Allowed files (positive surface):
- `src/flashx_diff_fuzz.py` (new module — Hypothesis strategies, differential
  oracle assertions, separate `--verify` / `--census` compiler harness, CLI).
- `tests/test_diff_fuzz_rung030.py` (new RED-first, skip-free, hermetic test
  suite exercising Hypothesis strategies, differential parity, negative-property
  rejection, separate `--verify`/`--census` dispatch, and temp-dir cleanup).

Must-not-touch / exclusions:
- **Interfaces are LOCKED** in `src/flashx_author.py`,
  `src/flashx_author_blueprint.py`, `src/flashx_author_preview.py`, and
  `src/flashx_ir/export_pixel_page.py` — do not alter existing public
  signatures unless a real differential counterexample is found and documented
  with a RED repro.
- Do NOT touch `.factory/` files, existing golden fixtures in `tests/_fixtures/`,
  or commit any fuzz artifacts or `.hypothesis/` cache directory.
- Never weaken a live guard or existing test to reach GREEN.

## Laws & Contracts (hard)

1. **Separate `--verify` and `--census` law (XOR trap):**
   `geometry_os_glyph/programs/pixel_page_compile.py:700-704` dispatches
   `--verify` XOR `--census` (passing both flags in one command silently skips
   `--census`). `compile_and_verify_separate()` MUST run `compile_rts`, then
   `pixel_page_compile.py ... --verify` (subprocess 1), then
   `pixel_page_compile.py ... --census` (subprocess 2) as TWO SEPARATE
   invocations, raising loudly if either returns non-zero.
2. **Scratch / OS-temp-only law (hermeticity):**
   - All fuzz-generated specs, `.rts.png` outputs, base words, and manifests
     MUST live inside `tempfile.TemporaryDirectory(prefix="flashx_fuzz_")` and
     be removed before returning (zero leftover `flashx_fuzz_*` paths in
     `tempfile.gettempdir()`).
   - All Hypothesis `@settings(...)` in tests MUST set `database=None` so
     running `pytest -q` never creates an untracked `.hypothesis/` folder in
     the repository.
3. **RED-LEG IDIOM (lane rule [10]):**
   Branch `tests/test_diff_fuzz_rung030.py` on
   `importlib.util.find_spec("flashx_diff_fuzz") is not None` with explicit
   `assert False` RED legs when the module is absent so unpatched HEAD exits
   `pytest` with `rc=1` (assertion failure), NEVER `rc=2` (collection error).
   Zero `pytest.skip` calls anywhere.
4. **Clean-room law:** zero third-party binary references; pure Python +
   `hypothesis` + stdlib only.

## Deliverable (`src/flashx_diff_fuzz.py`)

Public API (`__all__`):
- `valid_blueprint_strategy()`: Hypothesis composite strategy generating
  schema-valid multi-page blueprint dicts (`1..4` pages, disjoint widgets inside
  `(256, 200)` with `x+w <= 255` and `y+h <= 200`, doc-total `<= 32` widgets,
  `<= 16` actions, `<= 8` API endpoints, ASCII pool `<= 1024 B`, `clr_counts <= 8`,
  own tab at lowest depth per page).
- `check_differential_parity(blueprint: dict) -> dict`:
  - Builds via `from_blueprint(blueprint)` AND directly via equivalent `Author`
    calls; asserts byte-identical `export_pixel_page_spec` JSON + SHA-256.
  - Asserts `Author.budget()` matches exact emitted spec counts (`n_widgets`,
    `n_actions`, `n_apis`, `pool_bytes`, `clr_counts`) and all hard wire caps.
  - Asserts `render_spec_ascii(author) == render_spec_ascii(spec)` is pure
    ASCII and deterministic across repeated calls.
  - Returns a structured parity summary dict (`spec_sha256`, `n_pages`,
    `n_widgets`, `pool_bytes`, `clr_counts`).
- `compile_and_verify_separate(spec_path: Path, out_dir: Path, *, glyph_repo: Path | None = None, runner=subprocess.run) -> dict`:
  - Runs `compile_rts` into `out_dir`, then runs `--verify` and `--census` as
    two separate `runner(...)` calls (never combining both flags in one `argv`),
    asserting both exit `0`, and returns both exit codes and artifact paths.
- `main(argv=None) -> int`: CLI
  `python3 -m flashx_diff_fuzz [--examples N] [--seed S] [--compile-verify]`
  running N Hypothesis cases in OS temp scratch (`flashx_fuzz_` prefix),
  optionally running live separate `--verify` + `--census` when
  `--compile-verify` is passed, cleaning up all temp dirs, exiting `0` on pass
  and `1` on any counterexample.

## Acceptance Gates (RED-first)

- **GATE A (RED-first, unpatched HEAD):** Run `pytest -q tests/test_diff_fuzz_rung030.py`
  before implementing `src/flashx_diff_fuzz.py` — MUST fail with `rc=1`
  (explicit `assert False` RED legs, NOT `rc=2` import error).
- **GATE B (GREEN, Hypothesis differential suite):** Run
  `pytest -q tests/test_diff_fuzz_rung030.py` — MUST exit `0` with:
  1. `>= 50` Hypothesis-generated valid blueprints (`@settings(max_examples=50, database=None, derandomize=True)`) passing `check_differential_parity()` with zero mismatches and zero leftover `flashx_fuzz_*` temp files.
  2. Negative-property leg proving invalid mutations (e.g. `> 32` widgets,
     `y+h > 200`, disallowed action prefix, `POOL_CAP > 1024`) are rejected
     fail-closed with `AuthorError` / `BlueprintError` (proving the differential
     oracle can fail on real violations).
  3. Separate `--verify` / `--census` harness leg (with spy runner) asserting
     exactly two distinct compiler check invocations (`--verify` in call 1
     without `--census`; `--census` in call 2 without `--verify`) AND a
     negative leg proving non-zero `--census` raises even when `--verify`
     returned `0`.
  4. CLI `python3 -m flashx_diff_fuzz --examples 15 --seed 42` returns `rc=0`
     and leaves zero `flashx_fuzz_*` entries in temp.
- **GATE C (no-regression):** Full lane suite `pytest -q` stays GREEN (`rc=0`),
  existing goldens untouched, and zero `.hypothesis/` directory created in the
  repo tree.

## Failure evidence

The test suite MUST show RED (`rc=1`) on HEAD before `src/flashx_diff_fuzz.py`
exists, and the spy-runner negative leg + invalid-mutation negative legs MUST
demonstrate the gates fail loudly on injected violations (non-vacuity).

## Definition of done

- `src/flashx_diff_fuzz.py` and `tests/test_diff_fuzz_rung030.py` implemented
  and committed cleanly; `pytest -q` passes with zero skips and zero temp/cache
  leaks.
- Receipt (`.factory/receipts/rung030.md`) pins the fuzz interpreter/versions
  (`/usr/bin/python3`, `pytest 8.3.5`, `hypothesis 6.151.11`, `pytest-cov 7.0.0`),
  records RED -> GREEN outputs, and explicitly states **What PASS does NOT
  prove** (e.g., hermetic `pytest -q` uses the spy runner for the external
  `geometry_os_glyph` compiler unless `--compile-verify` is run on host; fuzz
  sampling `N=50` does not exhaust the infinite blueprint space).
