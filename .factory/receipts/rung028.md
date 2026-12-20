# RECEIPT — rung028: Lane tick — flashx — rung rung028

## What PASS proves
The tier-2 worktree verifier passed all gates in an isolated, net-isolated worktree:
  (evidence re-filed under '## Commands and outputs': 4 lines — rung256a)

## Commands and outputs (paired in the same fence)

# re-filed from '## What PASS proves' (rung256a)
```
net_isolation: landlock_fs_tcp (full fs rw/ro allowlists + tcp connect/bind denied)
  gate RED: PASS (rc=1) repro failed on HEAD
  gate GREEN: PASS (rc=0) patched tests pass
  gate SUITE: PASS (rc=0) regression suite clean
```
```bash
pytest -q
# rc=0
........................................................................ [ 14%]
........................................................................ [ 29%]
.............................................................s.......... [ 44%]
........................................................................ [ 59%]
...............................s........................................ [ 74%]
........................................................................ [ 89%]
....................................................                     [100%]
482 passed, 2 skipped in 2.55s

```

## What this does NOT prove (proof-limiting section)
- Worktree-gated tests only; no live comparison against the original application (clean-room: this builder context has no reference access; side-by-side verification is an operator pass).
- Perceptual/visual quality is not measured by pytest; visual rungs need the SSIM+pixel-diff pass before milestone promotion.

## Semantic review addendum (2026-12-20, operator batch audit — 13th–20th consecutive one-shot landings)

PASS. Batch-scanned the apply commit: lane bookkeeping only in
.factory (decision_log/repros/state.json — no ticket/queue edits), no
golden fixture churn, no skip() calls, rung023 deletions == the
authorized y>200 migrations + assembler multi-path. Post-host-verify
hygiene landed with this addendum (relay's 2 nits, both verified real
and fixed): (1) test_author_rung025 _leftover_temp_specs() scoped to
the SDK's own flashx_build_/flashx_check_ prefixes — was matching any
flashx_*.json in the host tempdir (flashx_shell_probe.json collision);
(2) flashx_author_preview bordered-box label avail off-by-one fixed
(x1-(x0+2), right border '|' survives). Status: SEMANTIC-REVIEWED.
