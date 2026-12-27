---
name: developer-lens-lab-continuation
description: Resume and advance Developer Lens Lab from live repository evidence while preserving its invented-data-first posture, product/lab authority split, generated contract seam, holdout integrity, deterministic fallback, and explicit owner gates. Use for lab implementation, contracts, artifact storage, experiments, corpus planning, methodology review, PR continuation, or handoff.
---

# Developer Lens Lab Continuation

## Resume from truth

1. Read `CLAUDE.md` (shared canon), `AGENTS.md`, `.agent-harness/tier.json`, `HUMAN_TODO.md`,
   and `docs/CURRENT_STATE.md`.
2. Refresh Git status, upstream, worktrees, PR/check state, and unresolved review threads.
3. Read only the objective-relevant product boundary, data policy, contracts, research programme,
   implementation ledger, experiment ledger, code, and tests.
4. Treat live Git and executable checks as stronger than state or ledger prose.

## Select one bounded vertical

Use `tools/cards.py` as the task source and choose the first dependency-safe active card. State its
owned paths, non-goals, acceptance behavior, rollback, focused checks, and stop condition. Use one
writer per checkout; parallel writers need separate coordinator-owned worktrees and disjoint paths.

## Codex routing

The estate's small-tier pool replaced GPT-5.6 Luna, retired 2026-12-18 (see `AGENTS.md` "Codex
routing"); its Haiku 5.5 member takes quick mechanical work and searches only. Once Sol/Terra
delegates, use the pool by default for paved, directly verifiable L1/L2 child work, including focused
implementation, tests, checks, formatting, and mechanical triage under an already-approved recipe,
not L3 design. Keep Terra/Sol children for genuinely judgment-heavy
investigation or review, or for implementing an already-approved L3 design. Authority, methodology,
cross-repo contracts, and final decisions remain coordinator-owned. Do not create a custom agent
or launch nested Codex merely to select a model. Preserve one-writer ownership, the declared
authority, and the repository's review and merge gates.

<!-- shared:protected-data-defaults start -->
Default to invented fixtures. Do not inspect or collect real repositories, generated product data,
credentials, browser profiles, caches, working trees, or provider accounts. Non-C0 lanes (including
network collection, real datasets, new classes/sinks, and durable indexes) stay closed until the
activation preconditions in `.agent-harness/governor.json` are mechanically true plus any remaining
task-specific owner gate in `HUMAN_TODO.md`. Synthetic-only external-model work does not activate a
real-data lane; external model calls and credential use require their own explicit gate. Selected C0
publication through lane P uses exact-transformation disclosure and the lane-P release review and
ordinary release gates. Durable cross-repo identity keys or joins are prohibited; stable-product
promotion stays product-governed. Constitution v2 authorizes lanes in principle but activates no
non-C0 lane by itself.
<!-- shared:protected-data-defaults end -->

<!-- shared:evaluation-integrity start -->
## Protect evaluation integrity

- Keep generator/seed-family identifiers out of features and reports.
- Group by repository or seed family and time; fit transforms and thresholds inside training only.
- Give the deterministic baseline the same selection budget as the candidate.
- Open a final holdout once and record the custody event immediately.
- Score offline PELT only on offline localisation unless a causal repeated-prefix wrapper was
  separately preregistered.
- Interpret invented results as mechanics/failure-handling evidence, never empirical validity.
- Preserve a complete deterministic fallback and allow a clean rejection decision.
<!-- shared:evaluation-integrity end -->

<!-- shared:continuation-friction-tasking-v1 start -->
Every material workaround, tooling hiccup, repeated friction or surprising divergence is logged in
docs/agent-system/FRICTION_LOG.md in the same hop and linked to an existing issue/card or durable
task. Capture is not permission to widen scope; never record PID, absolute local path, token, or
private identifier.
<!-- shared:continuation-friction-tasking-v1 end -->

## Prove and hand off

Run the focused check, then the full gate in `CLAUDE.md` for a code/config milestone. Review the
exact diff against `docs/PRODUCT_BOUNDARY.md`, `docs/DATA_POLICY.md`, and `docs/CONTRACTS.md`.
Non-trivial logic or methodology needs a fresh-context adversarial review. Update the implementation
ledger for code milestones, experiment ledger for run/holdout decisions, failure archive for killed
approaches, and current state only at a phase boundary.

Report changed, verified, NOT verified, failures/workarounds, docs-state sync, residual risk, human
actions, exact branch/HEAD/PR/check/worktree state, and one exact resume point.
