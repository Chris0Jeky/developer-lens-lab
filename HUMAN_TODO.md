# Human actions

The initiating owner instruction on 2026-08-06 commissioned `Chris0Jeky/developer-lens-lab` as a
public invented-data bootstrap. On 2026-08-08 the owner delivered constitution v2
(`docs/OWNER_CONSTITUTION.md`), which resolved several earlier questions in place; those are
closed below with their binding answers. Only genuinely open owner/legal/physical/external
actions stay unchecked.

- [x] **q-1 — Choose a license.** Resolved by constitution v2 (O1/B6): AGPL-3.0-only, copyright
  Cristian Tcaci, keeping a future commercial option open without public dual-licensing
  promises. Adding the licence text, notices, and community files is scheduled agent work in
  LAB-REL-01; q-7 gates only the CLA/external-contribution strategy, not the binding AGPL
  licence choice or its preparation.
- [x] **q-2 — Approve networked public-metadata corpus work.** Resolved by constitution v2
  (D3/D10): own and curated public data are authorised; the curated lane starts as a tiny
  allowlisted REST pilot. Execution stays gated on the activation preconditions in
  `.agent-harness/governor.json`, and each task still names exact allowlist, fields, budgets,
  retention, and deletion before running.
- [x] **q-3 — Approve generated dataset/artifact publication.** Resolved by constitution v2
  (O4): selected generated C0 JSON/HTML may ship as release assets after the lane-P release
  review with the exact transformation disclosed. Generated real/private outputs remain local;
  publishing any real-data-derived study still needs q-8.
- [x] **q-4 — Bounded product integration approved; model promotion remains prohibited.** On
  2026-08-07 the owner explicitly commissioned the synthetic `DeveloperLensMethodTrialView.v1`
  handshake, offline product route, exact C0 fixture, and product-before-lab merge order
  delivered by product PR #187 and lab PR #8. This approval is limited to the reviewed
  presentation artifact and honest `reject` story; it does not install or promote a model,
  activate real data, or make a general product claim.
- [x] **q-5 — Durable cross-repository artifact identity key.** Resolved by constitution v2
  (D4=PROV): no. Product commits and snapshot checksums stay provenance only, never join keys.
- [x] **q-6 — Reclassify the lab before storing C2/C3 or any real/private input.** Superseded as
  an owner question by constitution v2: real data is authorised, and the reclassification
  (tier flip, `sensitive_data=true`, executable deny/sink rules) is now a mandatory
  agent-executable activation precondition in `.agent-harness/governor.json` — it must land
  before any non-C0 input, but no further owner approval is required for it.
- [ ] **q-7 — Legal review of the AGPL/CLA strategy before accepting substantial external
  code.** Constitution v2 keeps relicensing rights open; a contributor agreement needs owner or
  legal review before broad external contribution. Small fixes and issue discussion may proceed
  under the public contribution policy. Agents will prepare `COMMERCIAL_OPTION.md` and a draft
  contribution policy for this review.
- [ ] **q-8 — Approve the final public transformation of any real-data study.** Per-study: the
  exact aggregation/aliasing/suppression/redaction applied to owner or curated real data must
  be reviewed before public release. Nothing to review yet.
- [ ] **q-9 — Supply real-data scopes (and any credentials) when the first own-data or
  curated-public task activates.** This is itself the final activation precondition (item 7 in
  `.agent-harness/governor.json`): once the technical preconditions 1–6 are green, agents
  present the exact repository scope and budgets, and the lane opens only after this sign-off.
- [ ] **q-10 — Select a remote telemetry destination if remote telemetry is ever enabled.**
  Local diagnostics ship first; remote stays disabled until the owner picks a provider and
  approves its privacy notice.
- [x] **q-11 — Aesthetic sign-off (T3).** Closed 2026-08-14 by explicit in-session owner
  approval of the delivered screenshot/video package v1 (full-page and above-the-fold report
  captures, scroll-through GIF, rendered CLI-demo transcript, and provenance manifest; the exact
  approved bytes are identified by the SHA-256 digests in the implementation ledger's 2026-08-14
  entry, and durable local copies were verified against those digests at delivery). The approval
  records aesthetic acceptance of that package only: it authorizes no tag, publication,
  release-asset attachment, or other owner-gated action, and the joint v0.1.0 tag remains blocked
  on the distinct product `Chris0Jeky/developer-lens::HUMAN_TODO.md::q-10(c)` release sign-off.
- [ ] **q-12 — Later: external umbrella brand and any commercial licence terms.** Keep current
  repository names internally; the external rebrand and commercial terms are deferred owner
  decisions.
- [ ] **q-13 — Remove two escaped community-bootstrap environments.** Without inspecting their
  contents, remove only the two targets identified in the session's private owner handoff from the
  public Codex shell temporary root. Their exact local names are intentionally not tracked. Both
  were confirmed present on 2026-08-09; the agent's exact recursive cleanup was denied before
  execution. This is machine hygiene only and does not authorize any data, model, telemetry,
  credential, publication, release or tag action.

## Owner inbox

Generated from the agent-hq decision inbox, the only source for these items. Answer in the estate cockpit or in chat; agents regenerate the list with `py -3 scripts/decisions.py render --write <this file> --repo <id>` in agent-hq, never by hand.

<!-- owner-inbox:begin (generated from agent-hq decisions; do not edit) -->
No open owner decisions in the agent-hq inbox for this repository.
<!-- owner-inbox:end -->
