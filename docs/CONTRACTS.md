# Contracts

Developer Lens is the producer and authority for product-owned research input schemas. The lab is
the consumer of generated, pinned snapshots and the producer of reviewed evaluation bundles.

## Compatibility window

Bootstrap targets `DeveloperLensResearchPack.v1` and `DeveloperLensEvaluationBundle.v1`. Changes
within v1 are additive and strict readers reject unknown schema versions. Missing relations are
declared `present`, `absent`, `unsupported`, or `intentionally_omitted`; missing is never zero.
Timestamps are canonical UTC, feature availability is distinct from event/collection time, and
identifiers are opaque and bundle-local.

The manifest path guard rejects named-home prefixes such as `~invented/private.json` and their
backslash equivalents, including surrounding whitespace. Rejections do not echo the supplied path.

ResearchPack has exactly seven relation slots: `coverage`, `repository_week`, `pr_episode`,
`ci_attempt`, `release_episode`, `collection_probe`, and `system_event`. A present relation names a
closed schema ID, observed row count, and content-addressed Parquet object. Every other state has a
controlled reason and no count or artifact. A present relation's file may not be empty, and rows in
any relation need a `coverage` relation with rows. C1 windows use ISO week boundaries, start at most
36 months before `generated_at` and end by it. The bootstrap validator accepts C0 only. Parquet
validation checks each versioned relation's exact column order and compatible Arrow types:
`string` or `large_string` for identifiers/codes and canonical UTC instants (including week/window
boundaries), `int64` for counts, and `float64` for metric values. Values must be finite and counts
non-negative. Only `expected_units`, `ready_at`, `merged_at`, and `completed_at` allow nulls,
including an all-null column inferred as Arrow `null`. Required fields reject null physical types
and null values even when the producer's inferred Parquet schema marks them optional. Numeric types
remain exact. Type/value errors name only the trusted relation and field, never the rejected value
or local path.

`schemas/research-pack/v1/consumer.schema.json` is the lab's generated strict-reader mirror, not the
canonical producer schema. Developer Lens publishes its canonical schema and invented fixture at
`research-contracts/research-pack/v1/`. The lab vendors only a pinned generated snapshot beneath
`vendor/developer-lens/research-pack/v1/`.

`dllab contracts sync --from <checkout> --ref <40-hex-commit>` will copy only the generated schema
and invented-fixture boundary. It records the product commit and snapshot byte checksums as
provenance. Those values are not cross-repository identity or join keys. Snapshots are generated and
must not be hand-edited.

Producer fixture validation preserves declared and inherited dialects in embedded Draft 7 and
Draft 2019-09 resources under the Draft 2020-12 root. The validator annotates an in-memory copy of
schema objects only; instance-valued keywords and the synchronized source bytes remain unchanged.
Unsupported dialects and unresolved or external references fail before snapshot writes. Reference
retrieval remains disabled.

The synchronized product fixture is a compatibility canary and may intentionally omit every
relation. WB-C1 separately materializes its invented `coverage` and `repository_week` Parquet
relations under that pinned product-owned schema, validates the resulting manifest with both the
producer JSON Schema and the lab runtime model, and hashes the actual manifest used for evaluation.
This does not claim the product fixture contained the benchmark rows or that a product runtime
generated the lab instance.

The lab returns an EvaluationBundle with preregistration, dataset/model cards, split/run manifests,
baseline/candidate results, calibration, abstention, leakage, resource, decision, and artifact
manifests. Bundle manifests are path- and identity-free. Nothing automatically imports the bundle
into Developer Lens. Repository, time, and seed-family partitions are disjoint. A decision is only
`reject`, `revise_once`, or `benchmarked`; even `benchmarked` is research evidence, never promotion.

`schemas/evaluation-bundle/v1/schema.json` is generated from the lab-owned Pydantic contract. Run
`dllab contracts render` only when intentionally changing a contract and `dllab contracts check`
in every proving pass. Unknown fields, non-`Z` timestamps, paths, provider/person identifiers,
unbounded counts, non-finite metrics, missing artifact references, and `ship` decisions fail closed.
The resource record contains deterministic workload counts, a workload checksum, and declared
budgets so byte-equivalent replay remains possible. For WB-C1, `evaluation_points` counts input
point opportunities across both methods: every train fit and inner-validation pass at every
threshold, then the selected-threshold test and final-holdout passes. `candidate_steps` counts
the BOCPD subset of those opportunities. Each pass counts all supplied series lengths, including
missing observations and abstained series; the single-family fit/validation fallback counts twice
because both passes execute. PELT is counted separately by `offline_series`. Volatile observed
wall-clock and RSS measurements belong in the run report and never participate in bundle identity.

The generated schemas encode closed object shapes, scalar bounds, canonical UTC patterns, and the
present-versus-unavailable null rules. Runtime Pydantic/Zod validation remains required for
cross-record invariants such as split disjointness, schema-ID matching, artifact linkage, and a
failed leakage check blocking a benchmarked decision. Third-party schema-only interoperability is
not claimed during bootstrap.

Each baseline/candidate result artifact reference must exactly match its artifact-manifest entry
in digest, `size_bytes`, and `media_type`; digest membership alone is insufficient. This cross-record
equality is enforced at runtime and is not expressible in the generated structural JSON Schema.

## Artifact resolution

Manifests carry `{sha256, size_bytes, media_type}` only. `.dllab/scopes/<opaque scope>/objects/`
derives the storage location from the digest, so no path enters a portable manifest. Writes publish
through a same-directory temporary file and atomic replace; reads verify digest and size. Scope
invalidation is confined to the validated scope root. Store admission and operations reject existing
or dangling symlinks and Windows junctions along the lexical root/parent chain before following them.
Select a real directory path with non-link ancestors; a symlinked temporary or home directory is
not an admitted artifact root. This lexical boundary is deliberate.
Crash durability, hostile same-user races between checks and filesystem operations, other Windows
reparse-point handling, quotas, and artifact signing remain explicitly deferred in
`HARDENING_BACKLOG.md` while all inputs are regenerable C0.

`dllab pack validate <pack.json>` validates the manifest alone. Add `--artifact-root <store>` to
validate referenced objects in the pack-ID scope, or add `--scope <opaque-id>` to select the exact
run-owned scope. `--scope` requires `--artifact-root`. The CLI validates the scope identifier even
when all relations are omitted; it never searches other scopes or infers one from the input path.

Full WB-C1 reports require the run manifest, bundle ID, and bundle's run ID to match the requested
run. Before rendering or writing, the report builder also requires the manifest's `lab_commit` to
match the bundle's producer commit and `deterministic_bundle_sha256` to match the verified bundle
object's digest. These checks bind recorded artifacts; they do not authenticate the producer.

The current Developer Lens AnalysisPack 1.0 and proposed Pack 2.0 disagreement is outside this seam.
The lab must not pretend that either is the ResearchPack contract.

## Method Trial presentation projection

Developer Lens also owns `DeveloperLensMethodTrialView.v1`, the narrow C0 presentation contract for
the rejected WB-C1 candidate story. The lab vendors only its generated structural schema beneath
`vendor/developer-lens/method-trial-view/v1/`; `dllab contracts sync-method-trial --from <checkout>
--ref <40-hex-commit>` reads that one fixed schema path from the exact Git object and records its
commit and checksum as provenance only. Draft 2020-12 is transport-shape validation, not semantic
acceptance: before writing, the exporter also enforces the product-equivalent cross-field rules for
run-bound commands, threshold viability, scorecard-derived gates and decision reasons, timeline
sequence, and case-role markers.

`dllab export method-trial <run-id>` reads an already validated, local, invented WB-C1 smoke run and
emits the product view. Full runs retain their generic EvaluationBundle report path and do not record
a MethodTrial projection. The exporter preserves measured-versus-unavailable values, seven ordered gates,
the explicit reject/fallback decision, and exactly three deterministic final-holdout windows:
no-change control, planted change, and instrumentation confound. PELT stays labelled offline
descriptive. Stable system aliases, seeds, filesystem paths, people, providers, and repository
identifiers never enter the projection.

This projection is not an EvaluationBundle replacement or a product-side EvaluationBundle parser.
The lab owns deterministic export from reviewed run artifacts; the product owns the canonical
schema, commits the exact reviewed C0 fixture bytes, validates them again, and decides what may be
shown. Neither repository treats commit/checksum provenance as a durable cross-repository identity
key or model-promotion authority.
