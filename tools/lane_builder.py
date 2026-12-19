#!/usr/bin/env python3
"""flashx factory-lane builder, driven by harness_first (two-tier harness).

Contract (software_factory builder adapter): placeholders
{repo} {prompt} {run_dir}:

    python3 tools/lane_builder.py --repo {repo} --prompt {prompt} --run-dir {run_dir}

Flow (Tier-1 execution-feedback loop, harness_first.tier1.core.Harness):

    executor  = LLM proposal via harness_first.pipeline.llm
                (HFS_LLM_URL / HFS_LLM_KEY / HFS_LLM_MODEL env; defaults to
                local Ollama qwen2.5-coder:14b-64k; HFS_BUILDER_TRANSPORT=cli
                switches to the agent-CLI generator transport instead)
    verifier  = worktree gates + pytest via harness_first WorktreeVerifier
                (RED proof, GREEN proof, full suite; net-isolated worktree)
    on OK     = explicit apply gate lands ONE core commit, then the receipt
                is written to .factory/receipts/<rung>.md and committed

Tier-2 containment is inherited from harness_first: the proposal is parsed
+ reward-hacking-scanned, verified in a THROWAWAY worktree, and nothing
touches the real repo until apply() — which is the journaled, revertable
gate. The builder never runs arbitrary code outside that pipeline.

Clean-room law is injected into every prompt (see CLEAN_ROOM_RULE below).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HFS_HOME = Path(os.environ.get(
    "HFS_HOME",
    "/home/jericho/projects/zion/projects/harness_first_software"))
SF_HOME = Path(os.environ.get(
    "SF_HOME",
    "/home/jericho/projects/zion/projects/software_factory"))
sys.path.insert(0, str(HFS_HOME / "src"))

from harness_first.tier1.core import Harness, Task, Verdict  # noqa: E402
from harness_first.tier1.events import EventLog  # noqa: E402
from harness_first.pipeline.llm import (  # noqa: E402
    LLMError, complete, resolve_config, test_connection)
from harness_first.pipeline.pipeline import PatchPipeline  # noqa: E402
from harness_first.pipeline.proposal import (  # noqa: E402
    ProposalFormatError, parse_solution)
from harness_first.pipeline.verifier import WorktreeVerifier  # noqa: E402

CLEAN_ROOM_RULE = (
    "CLEAN-ROOM LAW (binding): this repo clones the BEHAVIOR of a legacy "
    "authoring tool from docs/UI_SPEC.md and docs/CHARTER.md only. You MUST "
    "NOT seek, access, mount, or read any Wine prefix, Windows reference "
    "installation, or UI-capture artifacts anywhere on this machine; no "
    "assets, icons, or binaries from any reference may enter the repo. "
    "Work strictly from the committed spec files."
)

OUTPUT_FORMAT_RULE = (
    "OUTPUT FORMAT (mandatory, verbatim): exactly two fenced blocks. FIRST a "
    "```test block containing the new/updated pytest test code that proves "
    "the rung (real assertions, no reward-hacking). THEN a ```patch block "
    "with a unified diff (git format) OR FILE:/SEARCH:/REPLACE: sections "
    "(SEARCH text must occur exactly once; a section without SEARCH: is a "
    "full-file rewrite, allowed only for new/short files)."
)


class LanedPatchPipeline(PatchPipeline):
    """Tick-lock opt-out for the lane builder.

    PatchPipeline._check_tick_lock refuses to land while a software_factory
    tick holds .factory/tick.lock — guarding Apply's `git add -A` against
    racing the TICK's own staging. The lane builder is a SYNCHRONOUS child
    of the tick: the tick is quiescent (blocked on this subprocess) for the
    builder's whole lifetime, so the race the guard prevents cannot occur.
    This subclass skips the probe only when the builder itself set
    HFS_LANE_BUILDER=1 in its own environment; any other process using this
    module keeps the stock guard.
    """

    def _check_tick_lock(self) -> None:
        if os.environ.get("HFS_LANE_BUILDER") == "1":
            return
        super()._check_tick_lock()


def normalize_generator_output(raw: str) -> str:
    """Extract the final solution slice from a chatty generator transcript.

    Agent CLIs wrap their answer in UI chrome; the ```test / ```patch
    markers may sit mid-line, which the line-anchored fence scanner
    correctly ignores. Cut to the LAST ```test marker, keep everything
    through the patch block's closing fence line, so the scanner sees
    exactly two line-start blocks.
    """
    ti = raw.rfind("```test")
    if ti == -1:
        return raw
    pi = raw.find("```patch", ti)
    if pi == -1:
        return raw[ti:]
    m = re.search(r"^`{3,}[ \t]*\r?$", raw[pi + 8:], re.M)
    return raw[ti:pi + 8 + m.end()] if m else raw[ti:]


def extract_block(text: str, name: str) -> str | None:
    """First line-anchored ```<name> fenced block's body, or None."""
    m = re.search(r"^```" + re.escape(name) + r"[ \t]*\r?\n(.*?)^`{3,}[ \t]*\r?$",
                  text, re.M | re.S)
    return m.group(1) if m else None


def salvage_worktree(wt: str, base: str) -> str | None:
    """Worktree-diff salvage: if the generator transcript has no parseable
    solution but the agent DID change its throwaway worktree, synthesize
    the proposal from that diff (vs the pre-generator base, so agent
    commits count). The gates still judge it: the test block is an
    auto-RED wrapper (find_spec branch) that exec's the agent's own test
    sources, and the patch block is the worktree diff (repro path and
    .factory excluded).
    """
    def g(*argv: str) -> str:
        return subprocess.run(["git", "-C", wt, *argv], capture_output=True,
                              text=True).stdout

    g("add", "-A")
    diff = g("diff", base, "--", ".",
             ":(exclude)tests/test_ai_repro.py", ":(exclude).factory")
    if not diff.strip():
        return None
    names = [n for n in g("diff", base, "--name-only").split()
             if n.endswith(".py")]
    pkgs = sorted({n.split("/")[1] for n in names
                   if n.startswith("src/") and n.count("/") >= 2})
    test_srcs = [(n, Path(wt, n).read_text()) for n in sorted(names)
                 if n.startswith("tests/") and Path(wt, n).is_file()
                 and Path(n).name != "test_ai_repro.py"]
    if not test_srcs:
        return None
    lines = [
        "import importlib.util as _ilu",
        f"_pkgs = {pkgs!r}",
        "_missing = [p for p in _pkgs if _ilu.find_spec(p) is None]",
        "if _missing:",
        "    def test_red_leg():",
        "        assert False, f'auto-RED leg: packages absent on HEAD: {_missing}'",
        "else:",
    ]
    sources = [src for _, src in test_srcs]
    lines.append(f"    _sources = {sources!r}")
    lines.append(
        "    for _s in _sources:")
    lines.append(
        "        exec(compile(_s, '<generator_test>', 'exec'), globals())")
    return ("```test\n" + "\n".join(lines) + "\n```\n"
            "```patch\n" + diff.strip() + "\n```")


def refile_receipt_fences(text: str) -> str:
    """rung256a compliance: move any fenced block living under a
    non-canonical `## ` heading into '## Commands and outputs' (paired
    in the same fence). Harness-generated receipts file the gate summary
    under '## What PASS proves', which the factory demotes to
    SUPPLY-class; the fence content is real evidence, so it is re-filed
    under the canonical heading with provenance, not deleted.
    """
    lines = text.splitlines()
    out, canonical, cur_head, moved = [], None, None, []
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("## "):
            cur_head = ln
            if ln.startswith("## Commands and outputs"):
                canonical = len(out)
            out.append(ln)
        elif ln.startswith("```") and cur_head and not cur_head.startswith(
                "## Commands and outputs"):
            # capture the whole fence and re-file it
            fence = [ln]
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                fence.append(lines[i])
                i += 1
            if i < len(lines):
                fence.append(lines[i])
            moved.append((cur_head, fence))
            # leave a plain-text pointer where the fence was
            out.append(f"  (evidence re-filed under '## Commands and "
                       f"outputs': {len(fence) - 2} lines — rung256a)")
        else:
            out.append(ln)
        i += 1
    if not moved:
        return text
    block = []
    for head, fence in moved:
        block.append(f"# re-filed from '{head}' (rung256a)")
        block.extend(fence)
    if canonical is None:
        out += ["", "## Commands and outputs (paired in the same fence)"]
        canonical = len(out) - 1
        out.append("")
    out[canonical + 1:canonical + 1] = [""] + block
    return "\n".join(out) + "\n"


def factory_cli(repo: Path, *argv: str) -> None:
    """Run a software_factory verb against this repo (ticket set ...)."""
    env = dict(os.environ, PYTHONPATH=str(SF_HOME / "src") if (SF_HOME / "src").is_dir() else str(SF_HOME))
    r = subprocess.run(
        [sys.executable, "-m", "software_factory", "--repo", str(repo), *argv],
        env=env, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError(f"factory {' '.join(argv)} failed: "
                           f"{(r.stderr or r.stdout).strip()}")
    print(f"[lane_builder] factory {' '.join(argv)}: "
          f"{r.stdout.strip()}", flush=True)


def git(repo: Path, *argv: str, check: bool = True) -> str:
    r = subprocess.run(["git", "-C", str(repo), *argv],
                       capture_output=True, text=True, timeout=60)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(argv)} failed: {r.stderr.strip()}")
    return r.stdout.strip()


def rung_id_from_prompt(text: str) -> str:
    m = re.search(r"\b(rung[-_ ]?\d{1,4})\b", text, re.I)
    return re.sub(r"[^a-z0-9]", "", m.group(1).lower()) if m else "unknown-rung"


def title_from_prompt(text: str) -> str:
    for line in text.splitlines():
        s = line.strip().lstrip("#").strip()
        if s and not s.startswith(("Goal", "Stages", "Constraints")):
            return s[:80]
    return "untitled rung"


def receipt(card, rung: str, title: str, verify_cmd: str) -> str:
    v = card.verification
    proof = v.proof_summary()
    suite = next((g for g in v.gates if g.gate == "suite"), None)
    tail = suite.output_tail if suite else ""
    return (
        f"# RECEIPT — {rung}: {title}\n\n"
        "## What PASS proves\n"
        f"The tier-2 worktree verifier passed all gates in an isolated, "
        f"net-isolated worktree:\n```\n{proof}\n```\n\n"
        "## Commands and outputs (paired in the same fence)\n"
        f"```bash\n{verify_cmd}\n# rc={suite.rc if suite else '?'}\n"
        f"{tail}\n```\n\n"
        "## What this does NOT prove (proof-limiting section)\n"
        "- Worktree-gated tests only; no live comparison against the "
        "original application (clean-room: this builder context has no "
        "reference access; side-by-side verification is an operator pass).\n"
        "- Perceptual/visual quality is not measured by pytest; visual "
        "rungs need the SSIM+pixel-diff pass before milestone promotion.\n"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--attempts", type=int, default=6)
    ap.add_argument("--timeout-s", type=float, default=600.0,
                    help="per-LLM-call timeout")
    args = ap.parse_args()

    hfs_src = str(HFS_HOME / "src")
    os.environ["PYTHONPATH"] = (
        hfs_src + (os.pathsep + os.environ["PYTHONPATH"]
                   if os.environ.get("PYTHONPATH") else ""))
    repo = Path(args.repo).resolve()
    run_dir = Path(args.run_dir).resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    dispatch = Path(args.prompt).read_text()
    rung = rung_id_from_prompt(dispatch)
    title = title_from_prompt(dispatch)

    cfg = resolve_config()
    transport = os.environ.get("HFS_BUILDER_TRANSPORT", "api").lower()
    print(f"[lane_builder] transport={transport} model={cfg.model} "
          f"rung={rung}", flush=True)

    log = EventLog(run_dir / "events.jsonl")
    verifier = WorktreeVerifier(repo, timeout_s=args.timeout_s, log=log)
    pipeline = LanedPatchPipeline(verifier, log=log)
    verify_cmd = "pytest -q"
    state: dict = {"card": None, "parse_error": None}

    # Claim the rung FIRST (binding lane rule [0]); own commit so the
    # later apply() (git add -A) cannot sweep an uncommitted queue edit.
    # Resume-safe: an already-claimed rung (retry tick) skips the claim
    # mutation entirely, and a no-op staging never commits.
    os.environ["HFS_LANE_BUILDER"] = "1"
    qstate = json.loads((repo / ".factory" / "queue_state.json").read_text())
    r0 = qstate.get("rungs", {}).get(rung, {})
    resuming = (r0.get("status") == "IN_PROGRESS"
                and r0.get("claimed_by") == "flashx-builder")
    if resuming:
        print(f"[lane_builder] resuming claimed rung {rung}", flush=True)
    else:
        factory_cli(repo, "ticket", "set", rung,
                    "--status", "IN_PROGRESS", "--claimed-by",
                    "flashx-builder")
        git(repo, "add", ".factory/queue_state.json")
        if subprocess.run(["git", "-C", str(repo), "diff", "--cached",
                           "--quiet"], capture_output=True).returncode != 0:
            git(repo, "commit", "-q", "-m", f"claim({rung}): {title}")

    def executor(task, feedback):
        primed = os.environ.get("HFS_PRIMED_PROPOSAL")
        if not primed:
            # Auto-salvage fallback (2026-12-19): the post-tick helper
            # tools/auto_salvage.py captures failed attempts' debris into
            # .factory/primed/<rung>.txt so the next tick lands without
            # operator intervention. The gates still judge every byte;
            # nothing here skips RED/GREEN/SUITE or apply().
            auto = repo / ".factory" / "primed" / f"{rung}.txt"
            if auto.exists():
                primed = str(auto)
                print(f"[lane_builder] auto-salvaged proposal: {auto} "
                      "(gates still judge)", flush=True)
        if primed:
            # Salvage replay: a proposal extracted from a previous
            # generator run (e.g. a containment-breach salvage) is fed
            # straight into the normal gated flow. The gates still judge
            # every byte; nothing here skips RED/GREEN/SUITE or apply().
            print(f"[lane_builder] primed proposal: {primed} "
                  "(salvage replay; gates still judge)", flush=True)
            return Path(primed).read_text()
        parts = [OUTPUT_FORMAT_RULE, CLEAN_ROOM_RULE, dispatch]
        parts.append(
            "ECONOMY: cap yourself at ~25 tool calls. Do not run the full "
            "suite repeatedly; write the tests, implement, run the targeted "
            "tests once, fix, then FINISH. Your final assistant message "
            "MUST be exactly the two fenced blocks (```test then ```patch) "
            "and nothing else — no preamble, no summary, no session notes.")
        if state["parse_error"]:
            parts.append("PREVIOUS ATTEMPT was rejected before verification "
                         f"with: {state['parse_error']}\nRe-emit in the "
                         "mandatory output format.")
        repro_cache = repo / ".factory" / "repros" / f"{task.id}_repro.py"
        if repro_cache.exists():
            parts.append(
                "REPRO CACHE: a known-good test block from a previous attempt "
                f"is cached at .factory/repros/{task.id}_repro.py (relative to "
                "the worktree root). PREFER reusing it VERBATIM as your ```test "
                "block; only change it if a frozen ticket contract requires "
                "new tests. A repro that references a name the tree does not "
                "export (or any other collection error, pytest rc=2) wastes "
                "the whole attempt — rc=2 is refused by the RED gate.")
        if feedback:
            parts.append(f"PREVIOUS ATTEMPT FEEDBACK: {feedback}\n"
                         "Fix the named failures without regressing the "
                         "checks that already passed.")
        prompt = "\n\n".join(parts)
        # Containment: the generator prompt must NEVER carry the real
        # repo path — a yolo agent follows absolute paths and will edit
        # the protected tree (observed breach, tick 8). Rewrite repo
        # paths to a placeholder; the cli transport swaps in the
        # throwaway worktree path instead.
        prompt = prompt.replace(str(repo), "{GENERATOR_ROOT}")
        attempt = task.id  # rung id; attempts distinguished by feedback
        pf = run_dir / f"prompt_{attempt}_{len(state.get('hist', []))}.txt"
        state.setdefault("hist", []).append(pf.name)
        pf.write_text(prompt)
        if transport == "cli":
            # Cloud-orchestrator transport: the installed hermes CLI acts
            # as the Tier-2 generator inside a THROWAWAY detached worktree
            # (generator_workdir) — it can read the tree and run tests but
            # the real repo stays byte-identical until the explicit apply
            # gate. stdout is the proposal; same gates judge it.
            from harness_first.pipeline.llm import generator_workdir
            budget = int(os.environ.get("HFS_BUILDER_CLI_BUDGET", "1200"))
            # rung012 measured: complex rungs exhaust 30 turns mid-implementation
            # (3 consecutive GREEN failures, each "Iteration budget reached");
            # 45 gives complex rungs headroom without changing default behavior.
            max_turns = os.environ.get("HFS_BUILDER_MAX_TURNS", "30")
            base = git(repo, "rev-parse", "HEAD")
            with generator_workdir(str(repo)) as wt:
                gpf = run_dir / f"{pf.stem}_wt.txt"
                gpf.write_text(prompt.replace("{GENERATOR_ROOT}", str(wt)))
                argv = ["hermes", "chat", "--query-file", str(gpf),
                        "--oneshot", "--yolo", "--format", "text",
                        "--max-turns", max_turns,
                        "--run-budget", str(budget)]
                try:
                    r = subprocess.run(argv, cwd=wt, capture_output=True,
                                       text=True, timeout=budget + 120)
                except subprocess.TimeoutExpired as exc:
                    out = (exc.stdout or "")
                    if isinstance(out, bytes):
                        out = out.decode("utf-8", "replace")
                    print(f"[lane_builder] generator timeout at {budget}s; "
                          "salvaging partial stdout", flush=True)
                    r = None
                    stdout = out
                else:
                    stdout = r.stdout
                if r is not None and r.returncode != 0 and not stdout.strip():
                    raise LLMError(f"hermes generator rc={r.returncode}: "
                                   f"{r.stderr[-400:]}")
                sol = normalize_generator_output(stdout)
                try:
                    parse_solution(sol)
                    proposal_text = sol
                except ProposalFormatError:
                    proposal_text = salvage_worktree(wt, base) or sol
                # REPRO SPLICE SALVAGE (measured: rung012 parked 3x on a
                # one-token repro bug — rc=2 collection error). When the
                # previous gate failure was a RED collection error and a
                # known-good cached repro exists, the generator's fresh
                # repro is suspect: splice the cached test block over it
                # and keep the generator's patch. Costs one splice, saves
                # a wasted generator run + attempt.
                if (state.get("last_red_rc") == 2
                        and (repo / ".factory" / "repros" /
                             f"{task.id}_repro.py").exists()):
                    cached = (repo / ".factory" / "repros"
                              / f"{task.id}_repro.py").read_text()
                    gen_patch = extract_block(proposal_text, "patch")
                    if gen_patch is not None and \
                            extract_block(proposal_text, "test") != cached:
                        proposal_text = ("```test\n" + cached.rstrip()
                                         + "\n```\n\n```patch\n"
                                         + gen_patch.rstrip() + "\n```\n")
                        print("[lane_builder] RED rc=2 with cached repro: "
                              "spliced cached test block over the "
                              "generator's (patch kept)", flush=True)
                (run_dir / f"attempt_out_{len(state['hist']) - 1}.txt"
                 ).write_text(stdout)
                (run_dir / f"attempt_proposal_{len(state['hist']) - 1}.txt"
                 ).write_text(proposal_text)
                return proposal_text
        return complete(cfg, prompt, timeout_s=args.timeout_s)

    def verifier_fn(task, output):
        try:
            card = pipeline.diagnose(output)
        except ProposalFormatError as exc:
            state["parse_error"] = str(exc)
            return Verdict(ok=False, passed=0, total=1,
                           failures=[f"proposal rejected: {exc}"])
        state["parse_error"] = None
        v = card.verification
        gates = v.gates or []
        passed = sum(1 for g in gates if g.passed)
        total = max(len(gates), 1)
        # Record the RED gate outcome for the executor's splice salvage,
        # and cache the repro (test block) whenever RED passes — it is
        # then the known-good fallback for later rc=2 collection errors.
        red_gates = [g for g in gates if "red" in str(g.gate).lower()]
        state["last_red_rc"] = next(
            (g.rc for g in red_gates if not g.passed), None)
        if any(g.passed for g in red_gates):
            tb = extract_block(output, "test")
            if tb:
                cache = repo / ".factory" / "repros" / f"{task.id}_repro.py"
                cache.parent.mkdir(parents=True, exist_ok=True)
                if not cache.exists() or cache.read_text() != tb:
                    cache.write_text(tb)
                    print(f"[lane_builder] repro cached: {cache}",
                          flush=True)
        if v.ok:
            state["card"] = card
            return Verdict(ok=True, passed=passed, total=total)
        def fmt(g):
            base = f"gate {g.gate} failed (rc={g.rc}): {g.detail}"
            tail = (g.output_tail or "").strip()
            if tail:
                base += "\nLAST OUTPUT (pytest/runner tail — fix these exact failures):\n" + tail[-1500:]
            return base
        fails = [fmt(g) for g in gates if not g.passed]
        return Verdict(ok=False, passed=passed, total=total,
                       failures=fails or [f"failed at {v.failed_gate}"])

    harness = Harness(executor, verifier_fn, log=log)
    max_att = int(os.environ.get("HFS_BUILDER_ATTEMPTS", str(args.attempts)))
    task = Task(id=rung, description=title, max_attempts=max_att)

    try:
        outcome = harness.run(task)
    except LLMError as exc:
        print(f"[lane_builder] LLM transport failure: {exc}", flush=True)
        return 2

    if not outcome.ok:
        print(f"[lane_builder] rung {rung} FAILED after "
              f"{outcome.attempts} attempts; last feedback: "
              f"{outcome.feedback_last}", flush=True)
        return 1

    card = state["card"]
    result = pipeline.apply(card, message=f"{rung}: {title}")
    sha = result.commit_sha or git(repo, "rev-parse", "HEAD")
    print(f"[lane_builder] landed {sha[:12]}: {result.detail}", flush=True)

    rpath = repo / ".factory" / "receipts" / f"{rung}.md"
    rpath.parent.mkdir(parents=True, exist_ok=True)
    rpath.write_text(refile_receipt_fences(receipt(card, rung, title, verify_cmd)))
    git(repo, "add", f".factory/receipts/{rung}.md")
    git(repo, "commit", "-q", "-m", f"receipt({rung}): {title}")
    print(f"[lane_builder] receipt: {rpath}", flush=True)

    factory_cli(repo, "ticket", "set", rung,
                "--status", "LANDED", "--commit", sha[:12])
    git(repo, "add", ".factory/queue_state.json")
    if subprocess.run(["git", "-C", str(repo), "diff", "--cached",
                       "--quiet"], capture_output=True).returncode != 0:
        git(repo, "commit", "-q", "-m", f"land({rung}): {title} -> {sha[:12]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
