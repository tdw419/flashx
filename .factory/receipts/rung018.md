# RECEIPT — rung018: Lane tick — flashx — rung rung018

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
........................................................................ [ 18%]
............................................s........................... [ 37%]
........................................................................ [ 55%]
.....s.................................................................. [ 74%]
........................................................................ [ 93%]
..........................                                               [100%]
384 passed, 2 skipped in 0.73s

```

## What this does NOT prove (proof-limiting section)
- Worktree-gated tests only; no live comparison against the original application (clean-room: this builder context has no reference access; side-by-side verification is an operator pass).
- Perceptual/visual quality is not measured by pytest; visual rungs need the SSIM+pixel-diff pass before milestone promotion.

## Semantic review addendum (2026-12-19, operator-adjudicated relay audit)

PASS: all 6 gates verified in code; zero-churn color confirmed
(model.py:254-310, export_pixel_page.py:202-210); byte-identical golden
master proven. Findings 1-2 FIXED in 3cd5010 (validation-before-mutation;
real pageN-fallback test; callable oracle-hook invocation + rejection).
Finding 3 (first-tab depth order for multi-page tab bars) recorded as an
authoring note for the Arc 2 dogfood rung. Status: SEMANTIC-REVIEWED.
