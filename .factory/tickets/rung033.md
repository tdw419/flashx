# rung033 — Generated agent contract + --preview on check AND build

## Deliverable

1. **render_agent_contract()** in src/flashx_author.py — a ~60-line
   compact reference generated LIVE from describe_contract() (gate
   constants, helper signatures, wire formats) plus one pinned worked
   example and the failure taxonomy. Guardrail (relay-pinned): keep
   it compact (~60 lines); pin a test asserting
   docs/AGENT_CONTRACT.md == render_agent_contract() so the doc can
   NEVER drift from the live code — regeneration is a command, not a
   hand-edit.
2. **--preview flag on BOTH subcommands** (relay-pinned):
   - `build --preview`: after a successful compile, render every
     page via flashx_author_preview and print it after the verdict.
   - `check --preview`: works HERMETICALLY with no Rust toolchain —
     preview comes from the in-process spec (write_spec to temp),
     never from compile_rts; sandbox-safe instant layout
     verification for AIs anywhere.
3. render_agent_contract() itself must be hermetic (stdlib only, no
   toolchain, no network).

## Laws (hard)

- Additive only; plain-text verdicts unchanged without flags; golden
  masters byte-stable; skip-free hermetic tests; public model APIs
  only (rung007).

## Tests (RED first)

- docs/AGENT_CONTRACT.md == render_agent_contract() (drift-pin test
  IS the red leg: file written by the rung, test fails on any hand
  edit).
- contract ~60 lines (bound: 40..80) and contains every live constant
  from describe_contract() (assert no stale literals).
- check --preview renders 3-page ASCII on a machine with NO
  toolchain (simulated by refusing compile_rts via monkeypatch — must
  never be called on the check path).
- build --preview prints preview after OK verdict; build failure
  prints no preview; --preview absent -> output identical to HEAD
  (golden byte-stable).
