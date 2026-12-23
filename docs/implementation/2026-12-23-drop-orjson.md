# Finding numbers no longer need orjson

`finding_canonical.py` used orjson for one thing: the shortest digits that read back as the same
number. Python's own `repr` gives the same digits, so the dependency is gone. A finding's canonical
bytes and hash did not change.

orjson 3.11.9 had three open advisories with no fixed version (GHSA-x24x-6cph-g679,
GHSA-8w9h-qcf8-jg86 and GHSA-xx49-6mph-j9xm). The Lab passed it one number at a time and never used
it to read JSON, so none of the described paths was reached.

Checked: orjson and `repr` gave the same digits for 907,261 numbers, covering every power of two
with its neighbours, powers of ten and random bit patterns. The ECMAScript vectors in
`tests/test_finding_canonical.py` pass unchanged. Reverting this change brings the dependency back.
