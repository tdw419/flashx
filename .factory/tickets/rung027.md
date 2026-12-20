# rung027 — Declarative JSON blueprint loader (`src/flashx_author_blueprint.py`)

Allows AI agents and tooling to author pixel_page UIs as pure
declarative JSON instead of Python code, while routing 100% of
validation through `flashx_author` (ONE canonical gate stack — never a
second parallel validator).

## Deliverable (`src/flashx_author_blueprint.py`, stdlib only)

1. **Public API (`__all__`)**:
   - `BlueprintError(AuthorError)` — malformed blueprint structure
     (missing required keys, wrong container types, unknown top-level
     or widget keys).
   - `from_blueprint(data: dict) -> Author` — builds and returns a
     fully-gated `Author` (calls `author.build_doc()` before returning
     so write-time gates — doc-total 32, `POOL_CAP`, `WIN_H`, `MAX_CLR`,
     dangling targets — all run).
   - `load_blueprint(path) -> Author` — reads UTF-8 JSON from `path`
     and delegates to `from_blueprint()`.
   - `check_blueprint(path, out=None) -> Tuple[bool, str]` — mirrors
     `flashx_author.check`: loads via `load_blueprint(path)`, writes
     deterministic spec JSON to `out` when provided, and returns
     `(True, "OK <pages>/<widgets>")` or `(False, "FAIL <ExcName>: <msg>")`.
   - `main(argv=None) -> int` — CLI for
     `python3 -m flashx_author_blueprint check <blueprint.json> [--out spec.json]`
     (using the same `__main__` delegation idiom as `flashx_author` so
     exception/Author class identity stays unified).
2. **Blueprint JSON schema (clean, minimal, fail-closed on unknown keys)**:
   ```json
   {
     "width": 255,
     "height": 200,
     "nav_tabs": ["STATUS", "ZONES", "LOG"],
     "nav_x_slots": {"STATUS": 8, "ZONES": 34, "LOG": 60},
     "nav_colors": {"active": [46, 139, 87], "sibling": [105, 105, 105]},
     "pages": [
       {
         "name": "STATUS",
         "active_tab": "STATUS",
         "widgets": [
           {"type": "header", "text": "STATUS OVERVIEW", "rect": [8, 26, 110, 12], "color": [25, 42, 86]},
           {"type": "button", "text": "REFRESH", "action": "api:status.refresh", "rect": [8, 130, 50, 16], "color": [178, 34, 34]}
         ]
       }
     ]
   }
   ```
   - `width` defaults to `255`, `height` defaults to `WIN_H` (`200`).
   - `nav_tabs` (optional): when present, each page calls
     `page.nav_bar(nav_tabs, active=page_active_tab, x_slots=nav_x_slots, active_color=..., sibling_color=...)`
     before adding its `widgets`. `active_tab` defaults to `page["name"]`.
   - Per-page `nav_x_slots` (optional override on a page dict) is
     allowed so custom slot maps work too.
   - Each widget dict accepts `type`, `text`, `rect`, optional `action`
     (None -> uses `flashx_author`'s static default!), optional `color`.
     Unknown keys raise `BlueprintError` (fail-closed, no silent typo
     drops).

## Laws (hard)

- ZERO bypassed gates: every widget MUST be placed via `Author`,
  `Page.nav_bar()`, and `Page.widget()`. Never construct `Document` or
  `PlacedInstance` directly.
- Existing `src/flashx_author.py` gates and golden fixtures unchanged.
- Clean-room; no .factory edits; stdlib only.
- RED-LEG IDIOM (lane rule [10]): branch the repro on
  `importlib.util.find_spec("flashx_author_blueprint") is not None`
  with an explicit `assert False` RED leg when absent (pytest rc=1,
  never rc=2).

## Tests (RED first, skip-free, hermetic)

- Valid 3-page colored blueprint with `nav_tabs` builds cleanly,
  produces fixed non-jumping `x` slots, and emits deterministic spec
  JSON matching an equivalent hand-written `flashx_author` Python build
  byte-for-byte.
- Unknown keys / malformed schema raise `BlueprintError`.
- Overlapping widgets, `y+h > 200`, `> 32` total widgets, `POOL_CAP`
  overage, `MAX_CLR > 8`, and dangling `page:` targets all raise the
  exact `flashx_author` `AuthorError` subclasses (proving zero gate
  bypass).
- CLI `python3 -m flashx_author_blueprint check <file> --out <spec>`
  exits 0 on valid JSON (`OK 3/...`) and exits 1 on invalid JSON/gate
  failure without writing `--out`.
