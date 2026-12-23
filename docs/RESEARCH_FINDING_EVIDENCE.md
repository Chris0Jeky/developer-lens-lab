# Research finding evidence acceptance

The exporter verifies consistency of stored C0 evidence. It does not rerun an experiment or
establish the authenticity or empirical validity of a study.

## Source decisions and public gates are different contracts

WB-C1's source acceptance rule requires a positive baseline false-alert rate and a candidate
rate no greater than 80 percent of it. The public projection's improvement gate means only
strictly lower. A source decision is checked using the former rule; neither rule replaces the
other. All other carried source gate measurements, explicit selection viability, and recorded
reason order are checked before copying a decision.

A bundle without a stored MethodTrialView lacks threshold-selection evidence. It cannot prove
`benchmarked`. A `reject` can be transported only when all its recorded reasons equal the
failed rules established by its carried measurements. Missing selection, delay and confound
measurements remain unavailable; missing gate inputs never become fabricated zeroes or false
claims. A rejection based on an uncarried selection reason is refused as insufficient evidence.

WB-C1 has no registered `revise_once` evidence recipe. The transport schema retains that enum,
but this adapter refuses it rather than inventing a revision decision. Future non-reject source
formats need a separately reviewed evidence adapter; the current pinned MethodTrialView is a
rejection-only exhibit. Issue #97 remains open for broader outcome support; each future adapter
needs paired runtime proof for its newly supported outputs.

## Verify written bytes before publication

Finding export validates the in-memory projection, then writes a same-directory temporary file.
It rereads the actual written bytes through the bounded, link-refusing reader and validates their
schema, cross-field semantics, and privacy rules. The reread must also match both the intended
payload and its stable serialization exactly. Only then does atomic replacement publish it.

This is verification after writing the temporary output and before replacing the public destination.
It satisfies the written-file privacy check without publishing invalid bytes and then trying to
remove them. A rejected write preserves an existing destination and removes its temporary file.
The output digest therefore describes the bytes verified for publication. Source run artifacts
remain unchanged, and a final destination symlink is replaced without changing its target.

Eight new regressions failed on the former publisher and pass with this boundary. Together with
the existing finding exporter and CLI coverage, the focused selection passes 104 tests, including
the exact pinned Product golden fixture, repeated-byte equality, and whole-store immutability.
The tests inject denied serialized content and altered, oversized, malformed, or noncanonical
written bytes, and verify refusal before replacement. Full proof belongs in the delivering PR.

## Paired runtime proof for the canonical C0 fixture

The Product commit pinned until 2026-12-23 was `d8961cdbe794edb40d2ca221a267fe2728ade5d6`.
Its [successful hosted run 37083651542](https://github.com/Chris0Jeky/developer-lens/actions/runs/37083651542/job/111089338799)
checked out that exact commit and ran `npm run check`, including `check:research-finding`.
The runtime fixture suite passed nine tests; derived-gate, hardening, and model-promotion suites
passed six, four, and one tests respectively. The complete Product run passed 1,938 tests with
three skips.

The [runtime test at the pin](https://github.com/Chris0Jeky/developer-lens/blob/d8961cdbe794edb40d2ca221a267fe2728ade5d6/shared/researchFinding.test.ts)
reads the published fixture and calls `ResearchFindingSchema.parse`, then verifies round-trip
equality, its body hash, and semantic/privacy refusals. At that pin Product and Lab shared the exact schema
Git blob `21f243c1d9f6fd73a42771100e645ca2de34fd58` and fixture Git blob
`2e159c7fc1610271a9f7d491de2c47a9d52f992f`. Lab conformance/export tests require those canonical
fixture bytes, including their recorded timestamp and provenance.

On 2026-12-23 the pin moved to Product commit
`9290b38595d6123d6a3781d552b54d25625e2ae6` for the `confound_guard` text
(developer-lens #371). The schema Git blob is now `04cae08d1a0677ef460120c71e33ca0ee315452b` and the
fixture Git blob `d9b5d879b6c96a419f59dff0880974692e1da4a3`. Its
[successful hosted run 51318516199](https://github.com/Chris0Jeky/developer-lens/actions/runs/51318516199)
checked out that commit and ran `npm run check`. Product's test there parses both texts, and the Lab's
conformance test does the same.

This establishes paired runtime validation for the canonical invented rejection fixture.
It does not establish support for every possible finding or for the future non-reject adapter.
Rendering remains outside issue #97's scope; it is not an additional acceptance blocker here.

## View and receipt linkage

Before supplemental view measurements can be used, the view's ResearchPack producer commit
must match the verified input snapshot. Its custody digest must select a JSON reference in the
same EvaluationBundle's artifact manifest. During stored export, that reference must equal the
run manifest's custody reference, and its actual bytes must satisfy size and digest checks.
The existing receipt's event, run, generator, dataset checksum, parameter checksums, digest
shapes and finite nonnegative thresholds are checked. Only the receipt is read; no held-out
observations are accessed and no custody event is created.

The test fixture uses a new invented receipt and explicitly rehashes its linked bundle and
view. The historical release assets remain unchanged. Its public projection still must match
the exact Product golden finding file.

## Recovery evidence, 2026-10-03

This is a historical recovery record. PR #129 subsequently merged on 2026-10-18 at
`49cf50fa2ca71cf71b4c1e1c57a0580d05616fc9`; custody/threshold hardening followed through PR #182.
The environment limits and pending PR state below describe that earlier checkpoint, not the
current exporter or toolchain.

PR #130 merged at `540edfa568d2f65ed145c544acbadf5a92344087` after successful full Check
`37125888526`, Python compatibility `37125888506`, and independent review at head
`8537a1e5aee23856a0d827b0298542a56f304435`. PR #127 remains merged. The current #129 work is
the second and final bounded semantic review-fix round at that checkpoint, addressing 4173283404
and 4173326642.

Twenty-two focused evidence-helper tests pass on installed local dependencies. The new
integration cases require hosted full CI, including real CLI repeatability and source-store
immutability. No full local gate is claimed. The uploaded archive's forced tracked-file index
matches original-base tree `1d416e0087ff8be2e8240cc7ba326ae227a5b868`; current GitHub commits,
not the archive's age, remain publishing authority.

The old unpublished five-fix workspace is not available here. A local dependency installation
attempt failed with no matching package available; the existing hosted locked environment is
the verification route. Central implementation/friction-ledger append reconciliation remains
explicit closeout debt; this evidence file and the PR comments preserve the current facts.
