# Developer Lens · ResearchPack unit diagnostics (private candidate)

**Purpose:** Make a mismatched kind/unit visible without breaking v1 clients, inventing a vocabulary or changing WB-C1. This is a paired product/lab proposal for part of [product #182](https://github.com/Chris0Jeky/developer-lens/issues/182); it does not close the issue.

| Repository | Exact base | Candidate content |
|---|---|---|
| Chris0Jeky/developer-lens | f576bebfc70ddd7df9ea73fdef0f757f7148eac5 | TypeScript library + Vitest contract tests |
| Chris0Jeky/developer-lens-lab | a9250fcc889af3df4552c702a940b8d41492cc83 | Python library + pytest contract tests |

**Why advisory, not a gate?** Both v1 validators accept five kinds but neither checks their relationship to the unit. Only two literal unit/kind pairs are produced by the pinned synthetic sources: `count/count` in the [product generator](https://github.com/Chris0Jeky/developer-lens/blob/f576bebfc70ddd7df9ea73fdef0f757f7148eac5/scripts/generateResearchPack.ts) and `ratio/synthetic_index` in the [WB-C1 runner](https://github.com/Chris0Jeky/developer-lens-lab/blob/a9250fcc889af3df4552c702a940b8d41492cc83/src/developer_lens_lab/wbc1/runner.py). The rest of the world is not evidence. A new label like `hours` is **unprofiled**, not invalid. `duration_hours/count`, by contrast, uses one of the two observed unit names contrary to the producer-derived profile. This is a review signal, not proof of a mathematically invalid measure. No data or identifiers from personal sources were used.

**What changed:** Each patch adds two files, all 100644. No pre-existing files or schema bytes change. Call only *after* standard validation, explicitly and locally:

```ts
import { ResearchPackSchema } from './shared/researchPack.js'
import { diagnoseResearchPackUnits } from './shared/researchPackUnits.js'
const advisories = diagnoseResearchPackUnits(ResearchPackSchema.parse(raw))
```

```py
from developer_lens_lab.validation import validate_research_pack
from developer_lens_lab.contracts.research_pack_units import diagnose_research_pack_units
advisories = diagnose_research_pack_units(validate_research_pack(path_to_invented_c0_pack))
```

No network, writing, rewriting a pack, or app/CLI integration is performed by the helpers. Each diagnostic contains only a JSON Pointer, a stable code, and the expected known kind (or null), not free-text input. Codes compare exactly, without case folding. Unknown keys do not collide with JS object prototype properties.

## Apply / verify

In separate working copies at the two exact bases (use `git rev-parse HEAD` to verify), run `git apply --check /path/to/appropriate.patch` and then `git apply /path/to/appropriate.patch`. To roll back the uncommitted files use `git apply -R --check`, then `git apply -R` with the same patch. These candidate branches were published after owner approval; neither was merged or deployed.

1. Product: `npm ci`, then `npm test -- shared/researchPack.test.ts shared/researchPackUnits.test.ts` and `npm run check:research-pack`. If the runner refuses the tsx local IPC socket, the same generator entry point can be run as `node --import tsx scripts/generateResearchPack.ts --check`.
2. Lab: install its locked Python dependencies; from the lab root run `uv run --locked pytest -q tests/test_contracts.py tests/test_research_pack_units.py tests/test_wbc1_runner.py::test_smoke_run_materializes_complete_pack_and_reproduces`.
3. Parity: from the lab root run `uv run --locked python /path/to/verify_pair.py /path/to/product /path/to/lab` with Node on PATH and product dependencies installed. This uses a temporary unmodified local clone and the real default WB-C1 smoke runner; the clean-tree and holdout custody checks stay in force. It tests both standalone schemas, both validated-pack entry points and both new helpers on identical inputs.

## Observations, not projections

In the 25-cell matrix (five kinds × five unit labels), baseline v1 still admitted all 25 separately in each runtime and standalone schema. **Before:** no kind/unit classification. **After, if explicitly requested:** 2 observed matches, 8 known-unit mismatches, 15 unprofiled pairs. All 23 non-match diagnostics agree field-for-field in registry order and point to the correct array index in a single combined registry. Product fixture, lab-vendored fixture, empty registry and the actual smoke-generated WB-C1 pack each generated zero notices. See `parity.json`.

The lab vendor snapshot is pinned to a different historical product SHA; its own schema and fixture are not byte-identical to today's product copies. Neither snapshot was resynced. No performance or production error-rate claim is made.

**Decision before enabling enforcement:** define the controlled list (including aliases/case, duration, category and boolean semantics) with both consumers and a migration/version policy. Then update both runtimes, the generated schema, fixtures, and pinned lab snapshot in one coordinated release. Until then, making either diagnostic fatal, especially `unit_not_profiled`, would narrow v1 without authority.
