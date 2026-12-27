# Developer Lens Lab — Codex adapter

`CLAUDE.md` is the shared repository canon: identity, cold start, source-of-truth map, authority,
protected-data rule, run/prove gate, and handoff shape live there. Read it first and treat it as
binding; this file adds only Codex-runtime deltas. `uv run dllab context verify` enforces both.

## Codex continuation

Invoke `$developer-lens-lab-continuation` before implementation, contract, corpus, experiment,
artifact-store, or handoff work.

## Codex routing

Use `tools/cards.py` as the task source and choose the first dependency-safe active card. Use one
writer per checkout; parallel writers need separate coordinator-owned worktrees and disjoint
paths. GPT-5.6 Luna is retired (owner decision 2026-12-18); the estate's small-tier pool takes its
place here and wherever a prompt says "Sol/Terra/Luna routing". The Codex runtime note in the
estate's `docs/laws/routing.md` names the members and their order; do not copy it. Haiku 5.5, as a
pool member, still takes only quick mechanical work and searches here (`CLAUDE.md`).
Once Sol/Terra delegates, make the pool the default for paved, directly verifiable L1/L2 child
work, including focused implementation, tests, checks, formatting, and mechanical triage under an
already-approved recipe, not L3 design. Keep Terra/Sol children for genuinely judgment-heavy
investigation or review, or for implementing an already-approved L3 design. Authority, methodology,
cross-repo contracts, and final decisions remain coordinator-owned. Risk classes, routing, and protocols
live in `.agent-harness/governor.json` and `docs/agent-system/`; non-flagship orchestrators use the
Research Governor Lite prompt in `docs/agent-system/PROMPT_LIBRARY.md`. Do not create a custom
agent or launch nested Codex merely to select a model; preserve the declared authority and merge
rules.

## Prompts and friction (full rule in `CLAUDE.md`)

Executable prompts live only in `docs/agent-system/PROMPT_LIBRARY.md` behind stable IDs pinned by
`.agent-harness/prompt-parity.json`. Every active prompt tells Codex to read `AGENTS.md` first, then
the shared `CLAUDE.md` canon, invoke `$developer-lens-lab-continuation`, and follow Sol/Terra/Luna
routing — and tells Claude to read `CLAUDE.md` and use `dll-scout` (Opus 5.5 low), `dll-implementer`,
`dll-reviewer` and `dll-mechanic`. Human refs are always
`<owner>/<repo>::HUMAN_TODO.md::q-N`; a bare `q-N` fails the verifier, because product `q-8` and lab
`q-8` are different gates. Log material friction in `docs/agent-system/FRICTION_LOG.md` in the SAME
hop and link it to a task; capture is not permission to detour.

## Protected data (full rule in `CLAUDE.md`)

Invented fixtures only. Never inspect real repositories, provider accounts, credentials, browser
profiles, working trees, or generated product outputs; never track `.dllab`, run artifacts,
repository allowlists, provider IDs, local paths, or environment values.

## Prove and close

Run the focused check first, then the full gate in `CLAUDE.md` for a code/config milestone. Close
under changed / verified / NOT verified / failures and workarounds / docs-state sync / residual
risk / human actions / exact branch-HEAD-PR-check-worktree state / exact resume point.
