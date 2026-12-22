#!/bin/bash
# flashx LANDED Chain Kicker — zero-cloud local drain of OPEN rungs.
#
# Contract (operator GO 2026-12-21, guardrail #2): when the queue holds OPEN
# rungs, drain them with the LOCAL builder transport (lane_builder.py default:
# Ollama qwen2.5-coder:14b-64k on the RTX 5090) — zero cloud LLM tokens. The
# 45m flashx-lane-tick (HFS_BUILDER_TRANSPORT=cli) stays as the cloud
# escalation backstop for rungs the local tier cannot land, and the
# flashx-batch-synthesizer cron refills supply when OPEN == 0.
#
# Concurrency:
#   - .factory/tick.lock (inside software_factory) serializes factory ticks,
#     so a fire during an in-flight tick is a cheap no-op.
#   - /tmp/geos_gpu.lock (flock, non-blocking) serializes against PyTorch CUDA
#     training (Z5) and other heavy GPU work so Ollama is never pkilled
#     mid-build. If the lock is held, skip this fire silently.
#
# Failure posture: rc != 0 is logged and left for the CLI backstop tick and
# watchdog (no auto-salvage, no --force from this leg — those are escalation
# behaviors, not drain behaviors).
set -u
SF=/home/jericho/projects/zion/projects/software_factory
REPO=/home/jericho/projects/zion/projects/flashx
LOG=/home/jericho/.hermes/cache/scratch/flashx_chain_kicker.log
GPU_LOCK=/tmp/geos_gpu.lock

exec 9>"$GPU_LOCK" || exit 0
if ! flock -n 9; then
  echo "== kicker $(date +%FT%T): GPU busy (Z5/other), skipping fire ==" >> "$LOG"
  exit 0
fi

cd "$SF" || exit 0
echo "== chain kicker $(date +%FT%T) (local transport) ==" >> "$LOG"
# NOTE: HFS_BUILDER_TRANSPORT deliberately NOT set -> lane_builder default
# (local Ollama). HFS_BUILDER_ATTEMPTS=2 keeps worst-case fire duration
# bounded; a twice-failed rung is escalation work for the CLI backstop.
export HFS_BUILDER_ATTEMPTS=2
export HFS_BUILDER_MAX_TURNS=50
export WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1
timeout 3300 python3 -m software_factory --repo "$REPO" tick \
  --builder-timeout 1200 --verify-timeout 180 >> "$LOG" 2>&1
rc=$?
echo "rc=$rc" >> "$LOG"
exit 0
