# rung019 — Arc 2 dogfood: rebuild the zone_manager-style fixture through flashx_author (Tier 1 acceptance proof)

Spec: docs/AUTHOR_SDK_SPEC.md ("zone_manager.rts.png rebuilt through the
SDK is the acceptance proof for Tier 1").

## Deliverable

`tests/test_author_dogfood.py` (+ fixture module
`tests/fixtures_dogfood.py` if needed) — rebuild a zone_manager-style
multi-page document ENTIRELY through flashx_author (no hand-built IR),
then prove it end-to-end:

- 3+ pages, each declared with its OWN active tab first (depth order —
  the export names each page by its first tab in DEPTH order, not x;
  sibling nav tabs come after, even if a sibling sits further left in
  x. AuthorPageError catches the wrong order at call time).
- Every widget colored via the optional color field (pinned
  `"color": [r, g, b]` wire format) — first real exercise of the color
  path end to end.
- Nav tab bars share page: targets across pages (k-th DISTINCT
  first-tab law exercised deliberately).
- write_spec() green through ALL author-time gates; spec compiled via
  export_pixel_page.compile_rts() when the external toolchain is
  available (guarded test, two-branch, real assertions in both — no
  skips).
- Captured spec bytes committed as the Tier 1 acceptance artifact
  reference (tests/_fixtures/ may hold the golden spec if the test
  regenerates it deterministically).

## Laws (hard)

- Clean-room: geometry derived from flashx's own mailbox bounds and
  the SDK's legality gates — never reference bytes or captures.
- No .factory/ queue state or config edits.
- The SDK is the ONLY authoring path in this rung (dogfood law: if the
  SDK makes something unrepresentable, that is a FOUND BUG — record it
  in the receipt and fix the SDK in this rung, do not bypass it).

## Tests (RED first, skip-free, hermetic)

- The document cannot be built with wrong tab order (AuthorPageError).
- Caps/dedup/page law hold under the dogfood doc's size.
- compile_rts smoke: guarded two-branch (toolchain present → compile
  succeeds and the PNG is non-trivial size; absent → assert the spec
  bytes deterministically instead).
