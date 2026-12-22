# RECEIPT — rung037: Lane tick — flashx — rung rung037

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
........................................................................ [ 12%]
........................................................................ [ 24%]
........................................................................ [ 36%]
......................................................s................. [ 49%]
........................................................................ [ 61%]
............................................................s........... [ 73%]
........................................................................ [ 86%]
........................................................................ [ 98%]
.........                                                                [100%]
583 passed, 2 skipped in 3.21s

```

## What this does NOT prove (proof-limiting section)
- Worktree-gated tests only; no live comparison against the original application (clean-room: this builder context has no reference access; side-by-side verification is an operator pass).
- Perceptual/visual quality is not measured by pytest; visual rungs need the SSIM+pixel-diff pass before milestone promotion.

## Semantic review addendum (2026-12-21, operator audit + syntax fix)

PASS after one real semantic fix. The lane's bit-packing was correct
(contiguous 5-byte [x,y,w,h,btn_id] LE 4-byte words, placement-order
btn_id, --page/--btab-base) but the emitted SYNTAX was rejected by
the real assembler: ';' comments, '.equ NAME, VALUE', '.data 0x...'
-> glyph_assemble_words rc=1 "malformed label 'BTAB,'". Fixed to the
verified glyph syntax (// comments, .equ NAME VALUE, .glyph b0, b1,
b2, b3 LE bytes) and pinned by tests (syntax-law asserts: no ';',
no '.data ', no comma .equ). END-TO-END PROOF: exported
glyph_studio.py --page edit (6 entries, 8 .glyph words) and assembled
the UNCHANGED output with the real binary:
assembled 9 words -> rc=0; word0=0x0E180808, word1=0x18082200 —
bit-identical to the operator-relay's hand verification. Suite 576
passed / 2 skipped. 21 consecutive one-shot landings.
Status: SEMANTIC-REVIEWED.
