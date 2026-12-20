# rung025 — `build` and `describe` CLI subcommands (`python3 -m flashx_author`)

Grounded in rung021 (`check` CLI), rung023 (`compile_rts` release/debug
and `FLASHX_GLYPH_ASSEMBLER` resolution), and rung024 (`MAX_CLR=8`).
Package the complete author-to-`.rts.png` workflow and live gate
introspection into the `flashx_author` CLI so any human or external AI
can inspect live limits and build a `.rts.png` in one command.

## Deliverable (src/flashx_author.py, additive)

1. **`describe_contract() -> dict`** (exported in `__all__`): returns
   a deterministic dict built directly from the module's live constants
   (never duplicated literals):
   - `"mailbox_max"`: `MAILBOX_MAX`
   - `"win_w"`: `WIN_W`, `"win_h"`: `WIN_H`
   - `"max_widgets"`: `MAX_WIDGETS`
   - `"max_widgets_per_page"`: `MAX_WIDGETS_PER_PAGE`
   - `"max_actions"`: `MAX_ACTIONS`
   - `"max_api_endpoints"`: `MAX_API_ENDPOINTS`
   - `"pool_cap"`: `POOL_CAP`
   - `"max_clr"`: `MAX_CLR`
   - `"type_by_prefix"`: `dict(TYPE_BY_PREFIX)`
   - `"prefix_by_type"`: `dict(PREFIX_BY_TYPE)`
   - `"color_format"`: `"[r, g, b]"`
2. **`build_rts(script_path, out_path) -> Tuple[bool, str]`** (exported
   in `__all__`):
   - Validates `script_path` via `check(script_path, out=tmp_spec)` in
     a temp file. On failure, cleans up the temp file and returns
     `(False, message)` without touching `out_path`.
   - On gate PASS, delegates compilation to
     `flashx_ir.export_pixel_page.compile_rts(tmp_spec, out_path)` and
     cleans up `tmp_spec` in a `finally` block.
   - Returns `(True, f"OK {pages}/{widgets} -> {out_path}")` on success
     or `(False, f"FAIL {type(exc).__name__}: {exc}")` on failure
     (including `ToolchainError` when external binaries are absent —
     fail-closed, never leaves a partial output).
3. **CLI subcommands in `main(argv)`**:
   - `python3 -m flashx_author describe [--json]`: `--json` prints
     sorted deterministic JSON (`indent=2`); default prints readable
     `key=value` lines. Exit 0.
   - `python3 -m flashx_author build <script.py> --out <app.rts.png>`:
     calls `build_rts(script, out)`, prints the verdict line, exits 0
     on success or 1 on failure.
   - Existing `check` subcommand behavior and output format (`OK P/W`
     or `FAIL ...`) MUST remain 100% unchanged.

## Laws (hard)

- Stdlib only (`argparse`, `json`, `tempfile`); never import
  geometry_os toolchain Python modules — always shell out through
  `flashx_ir.export_pixel_page.compile_rts`.
- Clean-room; no .factory edits; public model APIs only (rung007).
- RED-LEG IDIOM: branch the repro on `hasattr(flashx_author, "build_rts")`
  and `hasattr(flashx_author, "describe_contract")` so unpatched HEAD
  fails with pytest rc=1, never rc=2.

## Tests (RED first, skip-free, hermetic)

- `describe` text and `--json` exit 0; parsed JSON matches every live
  constant on `flashx_author` (`WIN_H == 200`, `MAX_WIDGETS == 32`,
  `POOL_CAP == 1024`, `MAX_CLR == 8`, etc.).
- `build` on a gate-failing script exits 1 naming the failing gate and
  does not create `--out`.
- `build` with missing toolchain (pointed at empty `tmp_path` via
  `FLASHX_GLYPH_REPO` and cleared `FLASHX_GLYPH_ASSEMBLER`) exits 1
  naming `ToolchainError` and creates no `--out`.
- `build` success path (monkeypatching `flashx_author._compile_rts` or
  `flashx_ir.export_pixel_page.compile_rts` in test to write a dummy
  PNG to `out_path`) exits 0, prints `OK <pages>/<widgets> -> <out>`,
  and leaves no temp `.json` file behind.
- Existing `check` CLI tests and golden masters stay green/unchanged.
