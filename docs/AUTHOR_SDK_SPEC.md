# AUTHOR_SDK_SPEC — AI-friendly authoring layer over flashx_ir

Status: PROPOSED (adjudicated 2026-12-19; execution as flashx lane rungs
after rung017). This document is the verified evidence base — every claim
below was checked against the repo at HEAD aa243d3+ on 2026-12-19, with
two corrections to the originating relay noted inline.

## Problem

flashx_ir (1,464 lines) is a raw Flash-semantics model with zero
authoring affordances. The authoring surface is expert-hostile in ways
that cost full compile cycles:

1. **Naming contract is a string protocol.** Widgets are authored by
   naming PlacedInstances `prefix__TEXT__action` (export_pixel_page.py
   naming contract). Malformed names surface as NamingError at EMIT
   time — nothing at author time checks them.
2. **Page law is invisible at author time.** Pages are frames of the
   root timeline; content semantics are keyframe-REPLACE (not delta)
   and the k-th distinct first-tab rule. Violations surface downstream,
   not where the document was edited.
3. **Mailbox law fails late.** x/y/w/h bounds (0..255, w,h > 0, no
   negative origin) are checked at EMIT (MailboxError) — after the
   author already believes the document is done.
4. **No geometric legality check exists in this repo.** Containment /
   disjointness oracle (`spatial_oracle`, `check_disjoint`) is external
   geometry_os tooling; the flashx author has no programmatic gate and
   burned a full relay session verifying 7 rects by hand (zone_manager).
5. **Color does not reach the tile.** The widget schema is
   `{type,x,y,w,h,text,action}` — there is no color field ANYWHERE in
   the emit path (grep confirms zero fill/Color handling in
   export_pixel_page.py). Every widget renders white downstream.

## Correction to the relay's evidence (adjudication)

- **RELAY CLAIM 1 IS STALE.** "Placement transforms silently collapse
  every widget to the origin — the emitter only reads symbol outline
  bounds" is FALSE at current HEAD: the pinned geometry law transforms
  edge endpoints AND quadratic control points through the placement
  (`placed_bbox(doc, inst)`, export_pixel_page.py:169). Do not re-fix
  this; it would regress the pinned law.
- **TIER 3 IS NOT "zero runtime risk, already scoped."** Adding color
  means extending the pixel_page spec schema, which is pinned for parity
  with the SWF route and consumed by the geometry_os_glyph toolchain
  (frozen kernels; governance). The flashx side can emit an OPTIONAL
  `color` field, but rendering requires a consumer-side change — cross
  lane coordination, not a local patch.

## Tier plan

### Tier 1 — flashx_author.py SDK (the rung)

~300 lines on top of flashx_ir. Makes invalid documents
unrepresentable:

    from flashx_author import Author
    a = Author(255, 255)                      # mailbox bounds
    p = a.page("STATUS")                      # page law enforced here
    p.widget("tab", text="STATUS", action="page:status",
             rect=(8, 8, 48, 20), color=(0x2E, 0x8B, 0x57))
    a.write_spec("zone_manager.json")         # refuses unless ALL gates green

Author-time gates (each maps to an existing fail-closed law):
- naming: widget() takes structured args, generates the contract name —
  malformed names become unrepresentable, NamingError unreachable.
- page law: page() enforces first-tab distinctness + keyframe
  completeness; keyframe REPLACE semantics wrapped in page-scoped
  helpers so authors never hand-build frame N deltas.
- mailbox: rect validated against 255-bounds at widget() call time.
- geometry legality: BUILT-IN pure-Python gate inside flashx_author.py —
  containment + per-page AABB disjointness (exact for axis-aligned
  widget rects, hermetic, zero deps). No external dependency: the
  external spatial_oracle has NO published subprocess contract, so it
  is an OPTIONAL pluggable hook (`FLASHX_SPATIAL_ORACLE` env / ctor
  arg) wired only when geometry_os publishes one. Tests stay hermetic
  and skip-free (no skip-on-missing-binary branches — two-branch
  guards with real assertions if ever needed).
- color: carried as `PlacedInstance.color: Optional[Color] = None`
  (model.py) — omitted from to_dict() and _emit_widget() when None,
  the exact zero-churn pattern of PlacedInstance.name (rung013). DO
  NOT emit Shape.fill (mandatory on every Shape — would break
  byte-parity of every existing hand-built doc against the SWF
  route). Wire format pinned NOW: JSON array `[r, g, b]`, ints
  0-255, key "color". Consumer rendering (geometry_os_glyph) is the
  separate cross-lane change.
- tenant caps enforced at author time: max 32 widgets per page,
  16 actions total, 8 api: endpoints — closes the remaining
  compile-time overflow class (~15 lines).
- widget() argument validation (contract-name edge cases from
  _parse_widget_name, export_pixel_page.py:132-166): reject "__"
  inside text or action; reject non-ASCII text (the isascii law,
  line 145); normalize friendly type aliases to contract prefixes
  via TYPE_BY_PREFIX inverse (button→btn, text→txt, header→hdr,
  tab→tab, card→card); validate action against
  ^(page|api):[A-Za-z0-9_.-]+$; reject dangling page:<unknown>
  targets at write_spec() time.

### Tier 2 — layout solver (defer)

Given page count + widget inventory, emit oracle-legal disjoint rects
(footer-band patterns, subset footprints). Defer until a real dogfood
app (zone_manager rebuild) exercises the SDK shape — otherwise we
design the solver against guesses.

### Tier 3 — color end-to-end (cross-lane)

flashx side: optional `color` field (above). Consumer side: tile
renderer reads it — requires geometry_os_glyph coordination (frozen
kernels; needs that lane's GO). Do not attempt a flashx-only "fix".

### Tier 4 — schema-constrained emission for the builder (defer)

The rung016 stall was turn budget (fixed: 70 turns landed it), not
format compliance. Only revisit if format failures reappear.

## Ownership

flashx lane owns the SDK, the emitter changes, and this spec
(clean-room: behavior derived from flashx's own laws, never from
reference bytes). The geometry_os lane owns the oracle subprocess
contract and the consumer color change. zone_manager.rts.png rebuilt
through the SDK is the acceptance proof for Tier 1.

## First rung sketch (rung018, after rung017)

- src/flashx_author.py: Author/page/widget/write_spec with the gates
  above (color optional pass-through).
- tests/test_author_sdk.py: each gate refuses; a legal doc round-trips
  through export_pixel_page.write_spec byte-identically to a
  hand-built spec.
- docs: worked example from the zone_manager geometry (verified rects).

## Cross-lane handoff package (prepared 2026-12-19, Tier 3)

Ready for geometry_os_glyph pickup — flashx side is DONE and frozen
until the consumer lands:

- Golden artifact: tests/_fixtures/rung019_zone_manager_golden.json
  (3 pages / 24 widgets, every widget carrying "color").
- Wire contract (PINNED, rung018): widget color = "color": [r, g, b],
  ints 0-255, ABSENT when unset. No other color channel exists in the
  spec; "fill" never appears (Shape.fill is deliberately NOT emitted —
  zero-churn law).
- Optional oracle hook contract: FLASHX_SPATIAL_ORACLE (env or ctor
  arg) — currently a callable or 'module:attr' string invoked as
  oracle(rects) per page at write_spec time; a geometry_os-published
  subprocess contract can slot in without touching flashx callers.
- Live-compile branch: tests/test_author_dogfood.py compile smoke runs
  the real toolchain when FLASHX_GLYPH_REPO points at it (guarded
  two-branch, no skips).
- Consumer asks: (1) render widget color at tile emission; (2) publish
  the oracle subprocess contract if geometry_os wants the gate to be
  authoritative. Both need that lane's GO — kernels are frozen.

## EOF-marker: everything above is adjudicated; Arc 2 capture pass and
## cross-lane execution are the remaining human-gated items.
