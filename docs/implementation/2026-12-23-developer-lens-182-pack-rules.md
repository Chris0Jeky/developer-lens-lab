# Five research pack rules now match the product: developer-lens issue 182

The Lab's `ResearchPack` model accepted packs that the product's validator rejects. It now rejects:

- a C1 window whose start or end is not the Monday that opens an ISO week;
- a C1 window that starts more than 36 months before `generated_at`;
- rows in any relation without a `coverage` relation that has rows;
- a C1 window that ends after `generated_at` (new in the product too);
- a present relation whose file has zero bytes (new in the product too).

The same six rejected packs run in `tests/test_contracts.py` here and in `shared/researchPack.test.ts`
in Developer Lens. Several Lab tests built packs with rows and no coverage; they now store one
invented coverage row.

The last window rule covers C1 only. Issue 182 asked for every pack, but WB-C1's full benchmark runs
an invented timeline past its logical run date, and Method Trial v1 is frozen.

Not changed: the vendored producer schema and fixture, `consumer.schema.json`, `wbc1/` and
`release-assets`. `dllab pack validate` still accepts C0 packs only.

Since the second change on the same day, the Lab also refuses every feature ID and unit code the product
refuses, for example `DL.REPO.HEALTH.SCORE.v1`, `DL.developerOutput.v1` and the unit code `developer`.
The list is in `contracts/refused_names.py`, and a test compares it with the pattern in the vendored
product schema. The Lab's own `consumer.schema.json` is unchanged: it has a shorter list for feature IDs
and none for unit codes, so only the runtime model refuses every name.

Also still open in issue 182: the `feature_id` version suffix, matching `value_kind` to `unit_code`,
limiting `observed` to raw facts, closed reason codes, and uppercase name variants. Reverting the
first change makes the Lab accept the five kinds of pack above again; reverting the second, the names.
