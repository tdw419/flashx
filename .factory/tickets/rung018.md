# rung018 — flashx_author.py: AI-friendly authoring SDK (Tier 1)

Spec: docs/AUTHOR_SDK_SPEC.md (adjudicated 2026-12-19, commit b4b1727;
tightened 2026-12-19 after an edge-case relay review — the six gates
below are HARD requirements, not suggestions).

## Deliverable

`src/flashx_author.py` (~350 lines) — an authoring layer over flashx_ir
that makes invalid documents unrepresentable:

- `Author(w, h)` — mailbox bounds carried from construction (255 law).
- `Author.page(name)` — page law enforced at author time: k-th distinct
  first-tab rule, keyframe-REPLACE semantics wrapped in page-scoped
  helpers (authors never hand-build frame-N deltas).
- `page.widget(type, text=..., action=..., rect=(x,y,w,h), color=None)`
  — see validation contract below.
- `Author.write_spec(path)` — refuses unless EVERY gate is green.

## Gate contract (all enforced at author time)

1. **Naming** (unrepresentable, not detectable): widget() takes
   structured args and generates the `prefix__TEXT__action` contract
   name. Per _parse_widget_name (export_pixel_page.py:132-166):
   - reject `__` inside text or action at call time;
   - reject non-ASCII text (isascii law, export_pixel_page.py:145);
   - normalize friendly type aliases to contract prefixes via the
     TYPE_BY_PREFIX inverse (button→btn, text→txt, header→hdr,
     tab→tab, card→card);
   - validate action against `^(page|api):[A-Za-z0-9_.-]+$`;
   - reject dangling `page:<unknown>` targets at write_spec() time.
2. **Page law**: k-th distinct first-tab rule + keyframe completeness;
   keyframe REPLACE wrapped in page-scoped helpers.
3. **Mailbox**: rect validated against Author(w, h) bounds at call time.
4. **Geometry (BUILT-IN, hermetic)**: pure-Python containment + per-page
   AABB disjointness gate inside flashx_author.py — exact for
   axis-aligned rects, zero external deps, runs in tests. Per-page,
   never global (the global pass false-fails multi-page docs).
   OPTIONAL pluggable hook: `FLASHX_SPATIAL_ORACLE` env var / ctor arg
   for a future geometry_os subprocess contract — none is published
   today, so tests MUST NOT depend on an external binary and MUST NOT
   skip when it is absent (two-branch guards with real assertions only).
5. **Tenant caps** (author time): max 32 widgets per page, 16 actions
   total, 8 api: endpoints total.
6. **Color (zero-churn additive)**: `PlacedInstance.color:
   Optional[Color] = None` — omitted from to_dict() and _emit_widget()
   when None (the exact PlacedInstance.name pattern, rung013). DO NOT
   emit Shape.fill (mandatory on Shape; would break byte-parity of
   existing hand-built docs vs the SWF route). Wire format PINNED:
   `"color": [r, g, b]`, ints 0-255. Consumer rendering is a separate
   cross-lane change (geometry_os_glyph).

## Laws (hard)

- Clean-room: behavior from flashx's own laws, never reference bytes.
- Panel/model changes route ONLY through public model APIs (rung007 law).
- No .factory/ queue state or config edits.
- The pinned geometry law stands: placed_bbox transforms (do NOT
  "fix" placement transforms — adjudicated stale, would regress).
- Widget schema stays parity-compatible: color is OPTIONAL/additive.

## Tests (RED first, skip-free, hermetic, two-branch gi guards)

- Each gate refuses at author time (naming edge cases, page law,
  mailbox, per-page overlap, caps, dangling page targets).
- A legal doc round-trips through export_pixel_page.write_spec
  byte-identically to the equivalent hand-built spec (golden master,
  refreshed mechanically via tools/refresh_goldens.py if surface bytes
  change — they should not for this rung).
- Color pass-through: `"color": [r,g,b]` present when set, absent when
  None; existing golden masters unchanged (zero-churn proof).
- No test may skip on a missing external oracle; the built-in gate is
  the only dependency.
