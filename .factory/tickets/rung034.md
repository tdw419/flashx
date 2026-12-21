# rung034 — MAX_WIDGETS doc-total 32 → 60 (measured friction + cross-lane parity)

## Measured friction (this ticket's ground truth)

Building examples/factory_dashboard.py (operator dogfood, 2026-12-20):
the natural 4-page design — scaffold overhead (5 widgets/page x 4
pages = 20) plus real content — came out at 40 widgets and was
squeezed down to 30/32, cutting per-page detail. The cap is the
binding constraint on every real app, not a theoretical guard.

## Cross-lane parity

geometry_os_glyph landed rung445 (9f079ef2): MAX_WIDGETS = 60 in
programs/pixel_page_compile.py, landed 9/9 GREEN. The compiler's
PAGE_TABLE region is now sized for 60 x 20 bytes; flashx's 32 is
conservative-only. This rung matches the compiler exactly — the
rung023 parity law (author-time gates predict compiler acceptance
EXACTLY) requires it, and it directly un-chokes the dashboard class.

## Deliverable

1. MAX_WIDGETS_DOC_TOTAL: 32 -> 60 in src/flashx_author.py, plumbed
   from ONE constant shared by widget(), scaffold(), budget(), and
   describe_contract() (no duplicated literals — rung030's fuzzer
   census + rung026 budget read the same source).
2. MAX_WIDGETS_PER_PAGE unchanged (per-page cap stays as landed).
3. describe_contract() + docs/AGENT_CONTRACT.md reflect 60 — the
   contract regenerates from live constants (rung033), so run
   render_agent_contract() to regenerate the doc in the same commit
   (drift-pin test enforces it).
4. No other gate moves: POOL_CAP 1024, MAX_CLR 8, WIN 256x200,
   MAX_ACTIONS 16, MAX_APIS 8 unchanged until geometry_os widens
   them with receipts.

## Laws (hard)

- Skip-free hermetic tests; public model APIs only (rung007).
- Existing golden masters byte-stable (they are all far below 60; no
  fixture has >32 widgets).

## Tests (RED first)

- RED: a 40-widget document (e.g. 4 scaffold pages + content) fails
  write_spec today with the doc-total message; GREEN after the bump.
- budget() reports max 60; describe_contract() reports 60; contract
  doc regenerated matches render_agent_contract().
- A 61-widget document still fails (new ceiling enforced).
- All existing golden masters byte-stable.
