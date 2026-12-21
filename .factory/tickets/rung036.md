# rung036 — rts-harness Stage 1: prompt -> model -> gate-loop -> verified .rts.png

## Purpose (adjudicated 2026-12-21)

The missing piece between "an AI can author .rts.png files" and "a
prompt produces a VERIFIED tile": a thin orchestrator that (1) injects
the live agent contract, (2) prompts a model, (3) runs the model's
script through the hard gates, (4) feeds structured errors back for
retry, and (5) compiles + receipts on success. Stage 2 (live boot +
click verification, post-rung448) and Stage 3 (api:harness.generate on
the host pump) are OUT OF SCOPE here.

## Placement law

LIVES IN FLASHX: src/flashx_harness.py + `python3 -m flashx_harness`
CLI + callable library. NOT a new repo (precedent: rung030's
flashx_diff_fuzz.py). Zero duplication: the harness MUST NOT
reimplement check/build/preview/budget — it calls flashx_author's
public APIs in-process (import, not subprocess) so tests stay
hermetic and fast.

## Model adapter law

Credentials via EXISTING env convention only — HFS_LLM_URL,
HFS_LLM_KEY, HFS_LLM_MODEL (OpenAI-compatible chat completions; works
with local Ollama localhost:11434/v1 or frontier endpoints). Optional
--model/--url/--key CLI overrides. NO new config files, NO secrets in
code, NO network in tests (adapter is injected/mocked).

## Deliverable

`generate(prompt, *, model_adapter, max_retries=3, out_path=None)`:

1. Read docs/AGENT_CONTRACT.md (the 66-line system prompt, generated
   from live code — never a stale copy).
2. Ask the adapter for a flashx_author build() script given the
   contract + user prompt.
3. Hard gate loop: exec the script in a restricted namespace, call
   build(), run budget() + the same gates check --json enforces. On
   AuthorError / any failure: append the structured error JSON
   (gate/constant/actual/allowed/fix) + the ASCII preview to the
   conversation and retry, up to max_retries, fail-closed after.
4. On success: write_spec + compile via the SAME code path
   `python3 -m flashx_author build` uses (ToolchainError passes
   through if the geometry_os toolchain is absent — colorless builds
   still succeed), emit a JSON receipt {prompt, model, retries_used,
   pages, widgets, sha256 of the .rts.png + spec, out path}.
5. CLI: `python3 -m flashx_harness generate "<prompt>" --out
   app.rts.png [--model M] [--retries N]` — exit 0 with receipt JSON,
   exit 1 with the last structured error JSON on exhaustion.

## Laws (hard)

- The harness never ships an unverified tile: no receipt without
  gates green; no output file on failure (fail-closed cleanup).
- Tests use a scripted FakeAdapter (canned responses incl. a
  deliberately-broken first attempt) — ZERO network; retries, error
  feedback content, and receipt fields all covered RED-first.
- Keep it thin: target <= ~400 LOC + tests; anything that wants more
  is a new rung (Stage 2/3), not scope creep here.
- Public model APIs only; skip-free tests.

## Tests (RED first)

- FakeAdapter returning a broken script first (dangling target), a
  corrected script second: assert retries_used == 1, the second
  prompt CONTAINS the structured error JSON + fix hint, receipt
  sha256 matches the written file.
- Adapter exhausting retries: exit 1, no .rts.png written, last
  error JSON intact.
- generate() with a good script on attempt 1: retries_used == 0,
  single call.
- Contract injection: the adapter's first prompt contains the live
  AGENT_CONTRACT.md body (and fails loudly if the doc is missing).

## Pre-flight amendments (2026-12-21, relay audit — verified against code)

1. HERMETIC COMPILE SEAM: route the final compile through the
   existing monkeypatchable seam (flashx_author.build_rts /
   _compile_rts, exact rung025 test pattern — see
   tests/test_author_rung025.py:239-255) or an optional compile_fn
   kwarg. Inside the landlock worktree geometry_os_glyph is absent,
   so compile_rts raises ToolchainError; the tests must assert
   receipt["sha256"] against a faked compile, never skip().
2. FENCE EXTRACTOR: strip markdown code fences (```python ... ```)
   from model responses before exec — local models (qwen2.5-coder)
   fence by default; without this, attempt 1 burns on SyntaxError
   and wastes the retry budget. Fallback: if no fenced block is
   found, use the raw response.
3. PREVIEW-ONLY-IF-BUILT: attach the ASCII preview (render_spec_ascii,
   src/flashx_author_preview.py:201) to failure feedback ONLY when an
   Author with >= 1 page was actually constructed; a SyntaxError or
   pre-Author failure has nothing to render. The structured error
   JSON (gate/fix) is attached in EVERY failure case.
4. GREENFIELD GUARD: RED-leg test must import-guard the new module
   (importlib.util.find_spec("flashx_harness")) per the standard
   greenfield-module pattern so the RED stage fails for the right
   reason.
