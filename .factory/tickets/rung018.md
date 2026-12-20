# rung018 — flashx_author.py: AI-friendly authoring SDK (Tier 1)

Spec: docs/AUTHOR_SDK_SPEC.md (adjudicated 2026-12-19, commit b4b1727).

## Deliverable

`src/flashx_author.py` (~300 lines) — an authoring layer over flashx_ir
that makes invalid documents unrepresentable:

- `Author(w, h)` — mailbox bounds carried from construction (255 law).
- `Author.page(name)` — page law enforced at author time: k-th distinct
  first-tab rule, keyframe-REPLACE semantics wrapped in page-scoped
  helpers (authors never hand-build frame-N deltas).
- `page.widget(type, text=..., action=..., rect=(x,y,w,h), color=None)`
  — generates the `prefix__TEXT__action` contract name structurally
  (NamingError becomes unreachable); validates rect against mailbox
  bounds at call time (MailboxError becomes unreachable); color is
  carried on the IR and emitted as an OPTIONAL spec field (ignored by
  current consumers — additive, safe).
- `Author.write_spec(path)` — refuses unless EVERY gate is green,
  including geometry legality: containment + PER-PAGE disjointness via
  the external spatial_oracle (subprocess gate; per-page, never global —
  the global pass false-fails multi-page docs).

## Laws (hard)

- Clean-room: behavior from flashx's own laws, never reference bytes.
- Panel/model changes route ONLY through public model APIs (rung007 law).
- No .factory/ queue state or config edits.
- The pinned geometry law stands: placed_bbox transforms (do NOT
  "fix" placement transforms — adjudicated stale, would regress).
- Widget schema stays parity-compatible: color is OPTIONAL/additive.

## Tests (RED first, skip-free, two-branch gi guards)

- Each gate refuses at author time (naming, page law, mailbox, oracle
  gate failure path).
- A legal doc round-trips through export_pixel_page.write_spec
  byte-identically to the equivalent hand-built spec (golden master,
  refreshed mechanically via tools/refresh_goldens.py if surface bytes
  change — they should not for this rung).
- Color pass-through: optional field present when set, absent when not.
