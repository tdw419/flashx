# RECEIPT — rung040: Lane tick — flashx — rung rung040 (RESUMING a claimed rung)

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
........................................................................ [ 11%]
........................................................................ [ 23%]
........................................................................ [ 34%]
..............................................................s......... [ 46%]
........................................................................ [ 57%]
........................................................................ [ 69%]
........................s............................................... [ 81%]
........................................................................ [ 92%]
.............................................                            [100%]
619 passed, 2 skipped in 4.52s

```

## What this does NOT prove (proof-limiting section)
- Worktree-gated tests only; no live comparison against the original application (clean-room: this builder context has no reference access; side-by-side verification is an operator pass).
- Perceptual/visual quality is not measured by pytest; visual rungs need the SSIM+pixel-diff pass before milestone promotion.

## Semantic review (2026-12-22, Hermes second-checker)
Landed diff 78fe0323 inspected: +504 lines test_e2e_rung040.py only (plus
factory bookkeeping) — additions only, no churn; HEAD suite rc=0 (613
collected all pass). Arc 3 (R035-R040) complete. Same worktree-vs-landed
count delta noted (619 vs 613). Status: SEMANTIC-REVIEWED.
