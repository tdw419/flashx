# rung032 — Author.scaffold(...) + Author.plan(...) (boilerplate + earliest error)

## Deliverable

1. **Author.scaffold(pages, *, title=None, **author_kwargs)** —
   classmethod/factory emitting a correct multi-page skeleton: for
   each page, nav_bar(tabs=pages, active=name) + an hdr widget.
   Guardrail (relay-pinned): DEFAULTS to Author(255, WIN_H) with
   WIN_H=200 — NOT (255, 255) — so scaffolded footer_band() calls
   never trip rung023's visible-window gate. Returns the Author for
   further edits. Counts against the existing caps via the normal
   widget() path (no gate bypass).
2. **Author.plan(targets)** — declare the page:<target> set the
   document WILL contain. Once declared, widget() call-time checks
   reject a typo'd page:<x> target not in plan() ∪ already-defined
   pages (AuthorTargetError immediately, not at write_spec).
   Guardrail (relay-pinned): write_spec()'s dangling-target gate
   STAYS ACTIVE and fail-closed — plan(["status", "zones"]) and then
   forgetting to build "zones" still fails at write_spec. plan() is
   an early-warning, never a bypass.
3. plan() is optional; documents without a plan behave exactly as
   today (call-time plan check is a no-op when no plan declared).

## Laws (hard)

- Additive only; existing golden masters byte-stable; no new action
  classes; tenant caps unchanged.
- Skip-free hermetic tests; public model APIs only (rung007).

## Tests (RED first)

- scaffold: 3-page skeleton passes check() green; default dims are
  (255, 200); footer_band(16) after scaffold is y-safe; active tab
  is first in depth order on every page; caps still enforced
  (scaffold + 30 extra widgets > 32 total must fail).
- plan: typo'd target raises AuthorTargetError AT widget() call time
  when planned; forgetting a planned page still fails write_spec
  (fail-closed); undeclared-but-defined targets stay legal; no plan
  declared -> behavior identical to HEAD (golden byte-stable).
