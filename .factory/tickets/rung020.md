# rung020 — Tier 2: nav_bar helper, no-boilerplate static widgets, flow layout (docs/AUTHOR_SDK_SPEC.md)

Grounded in rung019's real dogfood geometry (3 pages / 24 widgets). The
three frictions the dogfood exposed are this rung's deliverables. All
helpers build ON TOP of widget() — every existing gate (naming, page
law, mailbox, geometry, caps, color) applies unchanged; no gate is
bypassed or relaxed.

## Deliverable (src/flashx_author.py, additive)

1. **page.nav_bar(tabs, active, x_slots=None)** — fixed-slot nav:
   each tab label keeps the SAME x slot on every page (no tab jumping
   between pages when rendered); the ACTIVE tab is emitted FIRST in
   depth order (page-naming law), siblings after, regardless of x.
   x_slots: explicit {label: x} mapping or deterministic default
   (left-to-right band, e.g. 8 + i*26). Y/size from a shared constant.
   Uses the normal k-th distinct first-tab path (AuthorPageError still
   fires if two pages claim the same target).
2. **widget(..., action=None) default for static types** — for non-
   tab/non-btn prefixes (txt, hdr, card), action=None auto-fills the
   self-referencing `page:<own page target>` boilerplate the 3-segment
   naming law requires. Explicit action always wins; tab/btn still
   REQUIRE an explicit action (they are the interactive surface).
   Tenant-safe: no new action class — the whitelist {page, api} is
   untouched.
3. **Flow layout helpers** — row(items, x, y, gap) / column(...)
   returning computed rects for widget(...), plus a footer-band helper
   (full-width bottom strip). Deterministic, pure arithmetic — the
   disjointness gate remains the referee. Scope discipline: flow
   helpers only, NO general solver this rung.

## Laws (hard)

- All six rung018 gates stay intact; helpers are sugar over widget().
- Tenant caps 32/16/8 unchanged; no new action classes.
- Zero-churn color pattern unchanged; golden masters in
  tests/test_author_sdk.py and tests/_fixtures/rung019_*.json must
  remain byte-stable (helpers must not alter existing emission).
- Clean-room; no .factory edits; public model APIs only (rung007).

## Tests (RED first, skip-free, hermetic)

- nav_bar: active-first depth order with x_slots fixed across pages
  (build 3 pages, assert each page's widget list order AND that each
  label's x is identical across pages); wrong active claim still
  raises AuthorPageError.
- Static default action: hdr/card/txt with action=None produce the
  self-referencing contract name; explicit action overrides; tab/btn
  without action still raise.
- Flow helpers: computed rects are disjoint (gate proves it), mailbox-
  legal, and a footer-band row wraps/rejects at the 255 boundary.
- rung019 dogfood rewritten using nav_bar + static defaults produces
  the SAME golden spec bytes (proves the sugar is behavior-neutral
  where the explicit path was already used).
