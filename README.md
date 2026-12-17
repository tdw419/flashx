# flashx — clean-room clone of Macromedia Flash MX (2002)

Re-creating the Flash MX authoring environment's look and behavior as
original code, following the playbook in `docs/CLONE_METHODOLOGY.md`.

## The core law

Clone behavior, never bytes. No binaries, assets, icons, themes, config,
or code from the reference ever enter this repository. Everything the
implementer sees passes through the written behavioral spec in
`docs/UI_SPEC.md`. The reference lives outside this repo and is a
non-dependency.

## AI-agent separation (provenance law)

- OBSERVATION context (operator session): runs the reference under Wine,
  captures behavior, distills the spec. Captures stay in scratch, never
  committed.
- HUMAN scrub: naming/structure/expressive artifacts are filtered from the
  spec before implementation rungs.
- IMPLEMENTATION context: fresh agent sessions that operate strictly from
  `docs/UI_SPEC.md`, with standing rules barring any attempt to access the
  reference installation. Implementation rungs are dispatched as isolated
  subagent tasks; they never see this session's transcript.

A clean room you cannot prove is not a clean room.

## Legal posture

See `docs/LEGAL_GATE.md` (pre-flight gate, five regimes). Summary:
personal/educational purpose, observation-only method (no decompilation),
no access-control circumvention, era patent expiry screen for a 2002
target, deliberate trade-dress divergence (palette family, icons, splash,
name).

## Deliberate divergences (trade dress)

- Name: flashx, not Flash or Macromedia branding.
- Palette: era-gray family sampled as RANGES; no brand-identical hex.
- Icon artwork, splash screen: original designs, era aesthetic only.
- Rendering: modern vector renderer, not a 2002 engine emulation.

## Build order

Grammar first, chrome last. Rungs land RED->GREEN->receipt. See
`docs/UI_SPEC.md` section ordering — interaction grammar is 90% of the feel.

## Verification

Shared fixture documents opened in original and clone; byte diffs of
emitted artifacts; e2e assertions for every interaction-grammar rule;
SSIM paired with raw pixel diffs for visual checks.
