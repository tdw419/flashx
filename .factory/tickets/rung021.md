# rung021 — flashx_author CLI validator + worked examples doc

Grounded in the rung019/rung020 dogfood. All helpers/gates exist; this
rung packages them for actual use.

## Deliverable

1. **`src/flashx_author.py` gains a `check` CLI** (`python3 -m
   flashx_author check <script.py>`): executes an authoring script that
   must end with a module-level `build()` function returning an Author,
   runs write_spec() against a temp file (ALL gates enforced), and
   prints a one-line verdict (OK <pages>/<widgets> or the failing
   gate's error). Exit 0/1. Stdlib argparse only; no network, no
   toolchain dependency. `--out <path>` writes the spec bytes.
2. **`docs/AUTHOR_SDK_EXAMPLES.md`** — worked examples, every one
   executable through the check CLI:
   - single-page status card (nav_bar + static defaults + footer_band);
   - multi-page tab bar with fixed slots (the rung019 pattern, with the
     depth-order rule called out explicitly);
   - colored widgets + the pinned `"color": [r, g, b]` wire contract;
   - caps/dedup errors shown as the CLI's failure output.
   Examples are LINTED BY TEST: each fenced python block is extracted
   and executed through check() in a subprocess-quiet harness (no
   skips).

## Laws (hard)

- Additive only: SDK API surface gains no new gates and changes none.
- Clean-room; no .factory edits; public model APIs only (rung007).
- The CLI never imports geometry_os toolchain code and never writes
  outside the --out path / temp dirs.

## Tests (RED first, skip-free, hermetic)

- check CLI: legal script exits 0 with OK line; gate-failing script
  exits 1 naming the gate; --out bytes == write_spec bytes.
- examples doc: every python block runs clean through the harness;
  an intentionally-broken block (marked) fails with the documented
  error class.
- Existing golden masters byte-stable (no behavior change).
