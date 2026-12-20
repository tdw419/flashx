# rung022 — Author-bounds pre-check hygiene (relay backlog nit)

Single-purpose hygiene rung fixing the rung020 semantic-review backlog
note: the nav_bar atomicity pre-check validates slot rects against
MAILBOX_MAX instead of the Author's actual dimensions, so an
Author(100, 100) with a sibling at x=90 passes the pre-check and then
fails inside widget()'s bounds check AFTER the active tab was already
placed — reintroducing exactly the partial-placement residue the
pre-check exists to prevent.

## Deliverable (src/flashx_author.py, one-line-class fixes)

1. In the nav_bar atomicity pre-check (and anywhere else a rect is
   checked against MAILBOX_MAX before placement), validate against
   the Author instance's real dimensions (w/h it was constructed
   with) — a rect must fit the AUTHOR, not the abstract mailbox cap.
2. widget()'s own bounds check stays authoritative and untouched;
   the pre-check is a fast-fail mirror, not a replacement.

## Laws (hard)

- Additive/behavior-narrowing only: legal documents keep producing
  byte-identical output (all golden masters byte-stable).
- Skip-free, hermetic tests; public model APIs only (rung007).

## Tests (RED first)

- Author(100, 100) + nav_bar with a sibling at x=90 (fits MAILBOX_MAX,
  overflows the author): raises BEFORE any placement — zero residue,
  no symbols leaked, first_tab_target unclaimed; valid retry works.
- Author(255, 255) behavior unchanged (existing tests prove it).
