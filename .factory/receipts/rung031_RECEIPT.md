
## Semantic review addendum (2026-12-20, operator audit)

PASS, verified live: check --json emits {"ok": true, pages, widgets}
on success and a parseable failure object on exit 1 — gate: "target",
fix: "point page:<t> at one of the defined pages listed in this
error" — the error now TEACHES the remedy (my own README-style
dangling-target mistake self-corrects from the error text alone).
Backward compat held (existing message text in the "error" field
unchanged); 28 rung031 tests green. Status: SEMANTIC-REVIEWED.
