# The finding's confound gate states its comparison: developer-lens issue 371

An exported research finding now says "Candidate confound false-alert rate does not exceed the baseline"
for `confound_guard`. The earlier text, "Candidate confound guard is measured", read as a statement
about measurement, so a failed gate looked like a missing one.

The vendored finding schema and fixture are the exact bytes of Product commit
`9290b38595d6123d6a3781d552b54d25625e2ae6`. The schema accepts both texts, so findings already exported stay
valid. Codes, verdicts and numbers did not change.

Not changed: the MethodTrialView schema, `wbc1/export.py` and `release-assets/v0.1.0`. Method Trial
v1 is frozen by the owner constitution, and its label waits for the owner. Reverting this change
restores the earlier pin and text.
