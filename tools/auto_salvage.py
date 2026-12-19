#!/usr/bin/env python3
"""Auto-salvage: turn a failed attempt's debris into a primed proposal.

Flashx lane post-mortem (2026-12-19): cold builder attempts regularly fail
their gates (RED-gate ordering, turn budgets) but leave a coherent uncommitted
implementation in the repo. Salvaging that debris used to be a manual cycle
(rung013, rung014, rung015). This helper automates it:

  after a FAILed tick, if the working tree holds debris AND the suite is
  green with it, assemble {test block, patch}, store it as
  .factory/primed/<rung>.txt, and reset the tree — the next tick's builder
  picks the file up (file-based primed fallback) and the gates judge every
  byte as usual.

Refuses to act when: a tick is in flight (tick.lock), no rung is claimed,
the debris does not make the suite green, the new tests would not fail on a
clean HEAD (RED shape), or the test block contains skip calls (the
reward-hacking scan would reject it anyway).
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

PY = "/usr/bin/python3"


def sh(args, cwd):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    args = ap.parse_args()
    repo = Path(args.repo).resolve()
    log = []

    # 1. a tick in flight? never touch the tree under it. A leftover lock
    #    with NO live tick is stale (dying tick's cleanup races us) — clear
    #    it and proceed; this is the recurring stale-lock op.
    lock = repo / ".factory" / "tick.lock"
    if lock.exists():
        live = subprocess.run(["pgrep", "-f", "tick --force"],
                              capture_output=True, text=True)
        if live.returncode == 0:
            print("[auto_salvage] live tick holds tick.lock; "
                  "not touching the tree")
            return 0
        print("[auto_salvage] stale tick.lock (no live tick); clearing")
        lock.unlink()

    # 2. find the claimed rung (the only rung salvage is for).
    q = json.loads((repo / ".factory" / "queue_state.json").read_text())
    rung = None
    for rid, r in q.get("rungs", {}).items():
        if r.get("status") == "IN_PROGRESS" and r.get("claimed_by"):
            rung = rid
            break
    if rung is None:
        print("[auto_salvage] no claimed IN_PROGRESS rung; nothing to salvage")
        return 0

    # 3. debris present?
    st = sh(["git", "status", "--porcelain"], repo)
    lines = [l for l in st.stdout.splitlines() if l.strip()]
    if not lines:
        print(f"[auto_salvage] {rung}: clean tree; nothing to salvage")
        return 0

    # 4. new (untracked) test files must exist — they are the RED block.
    untracked_tests = [
        l[3:] for l in lines
        if l.startswith("?? ") and l[3:].startswith("tests/test_")
        and l[3:].endswith(".py")
    ]
    if not untracked_tests:
        print(f"[auto_salvage] {rung}: debris has no new test file; "
              "refusing to fabricate a RED block")
        return 0

    # 5. mechanical golden-master refresh (GOLDEN-MASTER LAW): the debris
    #    likely changed surface bytes; refresh masters from real bytes
    #    BEFORE judging suite-green (the tool refuses loudly if it can't).
    #    Uses the repo's OWN copy — the tool anchors to its file location.
    rg = repo / "tools" / "refresh_goldens.py"
    if rg.exists():
        sh([PY, str(rg)], repo)
    else:
        print(f"[auto_salvage] {rung}: no tools/refresh_goldens.py in repo; "
              "skipping master refresh")

    # 6. the suite must be green WITH the debris (else it is not salvage,
    #    it is breakage).
    env = dict(os.environ, PYTHONPATH="src")
    suite = sh([PY, "-m", "pytest", "-q"], repo)
    # rerun with env (first run may lack it)
    if suite.returncode != 0:
        suite = subprocess.run([PY, "-m", "pytest", "-q"], cwd=repo,
                               capture_output=True, text=True, env=env)
    if suite.returncode != 0 or "failed" in suite.stdout:
        print(f"[auto_salvage] {rung}: suite not green with debris "
              f"({suite.stdout.strip().splitlines()[-1] if suite.stdout else 'no output'}); "
              "leaving debris for manual review")
        return 0

    # 6. skip-call scan (the factory reward-hacking scan bans skip calls).
    test_src = "\n\n".join(Path(repo, t).read_text() for t in untracked_tests)
    if "skip(" in test_src or "pytest.skip" in test_src:
        print(f"[auto_salvage] {rung}: test block contains skip calls; "
              "the reward-hacking scan would reject it — manual fix needed")
        return 0

    # 7. RED shape on a clean HEAD copy: the block must FAIL there (rc=1,
    #    not rc=2 collection errors).
    red_wt = Path("/home/jericho/.hermes/cache/scratch/_salvage_red_check")
    sh(["git", "worktree", "remove", "--force", str(red_wt)], repo)
    sh(["git", "worktree", "prune"], repo)
    wa = sh(["git", "worktree", "add", "--detach", str(red_wt), "HEAD"], repo)
    if wa.returncode != 0:
        print(f"[auto_salvage] {rung}: cannot create RED-check worktree: {wa.stderr}")
        return 0
    try:
        for t in untracked_tests:
            Path(red_wt, t).parent.mkdir(parents=True, exist_ok=True)
            Path(red_wt, t).write_text(Path(repo, t).read_text())
        red = sh([PY, "-m", "pytest", "-q"] + untracked_tests, red_wt)
        # run with src path too
        red = subprocess.run([PY, "-m", "pytest", "-q"] + untracked_tests,
                             cwd=red_wt, capture_output=True, text=True,
                             env=dict(os.environ, PYTHONPATH="src"))
        if red.returncode == 0 or red.returncode == 2:
            print(f"[auto_salvage] {rung}: RED shape not satisfied on clean "
                  f"HEAD (rc={red.returncode}); not priming a doomed proposal")
            return 0
    finally:
        sh(["git", "worktree", "remove", "--force", str(red_wt)], repo)
        sh(["git", "worktree", "prune"], repo)

    # 8. assemble the proposal (patch excludes .factory churn).
    sh(["git", "add", "-A"], repo)
    patch = sh(["git", "diff", "--cached", "HEAD", "--",
                ".", ":(exclude).factory"], repo)
    if not patch.stdout.strip():
        print(f"[auto_salvage] {rung}: patch empty after excluding .factory")
        return 0
    note = (
        f"# {rung} auto-salvaged proposal — captured from failed-attempt\n"
        f"# debris by tools/auto_salvage.py; suite green with debris,\n"
        f"# RED shape verified on clean HEAD, skip-free. Gates judge.\n\n")
    proposal = (note + "```test\n" + test_src.rstrip() + "\n```\n\n"
                + "```patch\n" + patch.stdout.rstrip() + "\n```\n")
    out = repo / ".factory" / "primed"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{rung}.txt").write_text(proposal)

    # 9. reset the tree — the builder must apply onto a clean HEAD
    #    (rung015 lesson: priming a patch against a dirty tree fails apply).
    sh(["git", "reset", "--hard", "HEAD"], repo)
    sh(["git", "clean", "-fd", "src", "tests"], repo)

    print(f"[auto_salvage] {rung}: primed proposal written "
          f"({len(proposal)} chars, {len(untracked_tests)} test file(s)); "
          "tree reset to HEAD; next tick lands it through the gates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
