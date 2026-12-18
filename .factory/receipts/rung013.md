# RECEIPT — rung013: pixel_page bridge (.rts.png)

## What PASS proves

The full suite (186 cases: 169 baseline + 17 new) is green on HEAD with
the rung013 patch applied, so these invariants hold, observed across the
gated RED and GREEN states: the repro yields pytest rc=1 on the UNPATCHED
tree (exactly one intentional red-leg failure, `test_pixel_page_red_leg`)
and rc=0 with the patch — a two-state gate with real activity on both
sides. The emitter laws are fail-closed and assertively tested: mailbox
law refuses negative coords, degenerate dims, and >255 widgets with a
named error listing the offending widget; the action whitelist refuses
anything outside `page:`/`api:`; invisible layers are skipped; widget
emit order is deterministic as (layer_index, depth); unnamed placements
are reported in a per-page `skipped` count rather than dropped silently;
naming-contract parsing covers tab/btn/txt/hdr/card with the
`prefix__TEXT__action` -> type/text/`page:|api:` mapping; page placement
snapshots are cumulative per depth across a 2-frame document (Move-merge
semantics); `write_spec` emits deterministic bytes (sorted keys, 2-space
indent, trailing newline); the `PlacedInstance.name` extension round-trips
named and unnamed instances through existing JSON while `to_dict` omits
"name" when None — zero golden-master churn (all R001–R012 masters pass
unchanged, observed: 169 baseline cases green with no master refresh).

## Commands and outputs (paired in the same fence)

```bash
cd .                          # repo root
git apply is unavailable in the sandbox; applied via patch(1):
patch -p1 --fuzz=3 < /home/jericho/.hermes/cache/scratch/rung013_patch.diff
# patching file src/flashx_ir/export_pixel_page.py
# patching file src/flashx_ir/model.py
# patching file tests/test_pixel_page.py

cd .                          # GREEN gate: full suite on patched HEAD
PYTHONPATH=src /usr/bin/python3 -m pytest -q
# ..........................................   [100%]
# 186 passed in ~1.2s

cd .                          # RED gate re-proof on unpatched HEAD copy
cd /home/jericho/.hermes/cache/scratch/rung013_verify/red && PYTHONPATH=src /usr/bin/python3 -m pytest -q
# 1 failed (test_pixel_page_red_leg), 169 passed
```

## What this does NOT prove (proof-limiting section — required)

- No *visual* verification of the compiled page: a post-landing smoke
  compile DID run (`compile_rts` on a 2-page doc at /tmp/r013_smoke_spec
  .json -> /tmp/r013_smoke.rts.png, PNG 4096x4096 RGBA, 132390 bytes,
  manifest emitted), proving the toolchain shell-out works — but nobody
  has booted that page in a tenant to see it rendered. Visual
  verification is the Arc-2 dogfood pass.
- Landing provenance: this rung was authored by a cloud generator in a
  disposable worktree and landed by the operator on explicit Jericho GO
  while rung012 held tick.lock — it did NOT pass through the lane's
  in-band gates (RED/GREEN were proven off-lane on clean HEAD copies,
  both stated above). The auto-adjudicator has not reviewed it.
