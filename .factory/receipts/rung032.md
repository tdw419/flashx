# RECEIPT — rung032: Lane tick — flashx — rung rung032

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
........................................................................ [ 13%]
........................................................................ [ 26%]
........................................................................ [ 40%]
..............................s......................................... [ 53%]
........................................................................ [ 66%]
..............s......................................................... [ 80%]
........................................................................ [ 93%]
...................................                                      [100%]
537 passed, 2 skipped in 3.01s

```

## What this does NOT prove (proof-limiting section)
- Worktree-gated tests only; no live comparison against the original application (clean-room: this builder context has no reference access; side-by-side verification is an operator pass).
- Perceptual/visual quality is not measured by pytest; visual rungs need the SSIM+pixel-diff pass before milestone promotion.

## Semantic review addendum (2026-12-20, operator audit)

PASS, verified live: scaffold(['status','zones','log']) creates the
3-page skeleton with tabs above the 200 line (default dims
Author(255, WIN_H=200) confirmed at src/flashx_author.py:967), plan()
present (:933), 8 rung032 tests green. Incidental gate proof: a
duplicate a.page('status') after scaffold correctly raised
AuthorPageError with a fix hint. Status: SEMANTIC-REVIEWED.
