"""The names the product refuses in a research pack, ported from its `shared/researchPack.ts`.

A test compares FEATURE_CODE_PATTERN with the pattern in the vendored product schema, so a change in
the product shows up here when that schema is next synced.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

CONSTRUCT_TERMS = (
    "engagement",
    "importance",
    "activity",
    "health",
    "maturity",
    "confidence",
    "productivity",
    "performance",
    "wellbeing",
    "leaderboard",
    "ranking",
    "score",
    "rating",
    "grade",
    "effectiveness",
    "efficiency",
    "impact",
)
PERSON_TERMS = (
    "person",
    "persons",
    "people",
    "individual",
    "individuals",
    "contributor",
    "contributors",
    "developer",
    "developers",
    "author",
    "authors",
    "committer",
    "committers",
    "reviewer",
    "reviewers",
    "employee",
    "employees",
    "engineer",
    "engineers",
    "teammate",
    "teammates",
    "team_member",
    "team_members",
    "teammember",
    "teammembers",
    "username",
    "usernames",
    "user_login",
    "user_logins",
    "userlogin",
    "userlogins",
    "headcount",
    "headcounts",
    "seniority",
    "seniorities",
)
# Refused with anything joined behind them, such as `developerOutput`.
PERSON_PREFIXES = (
    "person",
    "people",
    "individual",
    "contributor",
    "developer",
    "committer",
    "reviewer",
    "employee",
    "teammate",
    "teammember",
    "username",
    "userlogin",
    "headcount",
    "seniority",
)
JOINED_SUFFIXES = (
    "id",
    "ids",
    "url",
    "urls",
    "output",
    "outputs",
    "count",
    "counts",
    "metric",
    "metrics",
    "measure",
    "measures",
    "score",
    "scores",
    "rating",
    "ratings",
    "ranking",
    "rankings",
    "rate",
    "rates",
    "hours",
    "activity",
    "engagement",
    "performance",
    "productivity",
    "effort",
    "impact",
    "experience",
)
PERFORMANCE_TERMS = (
    "performance",
    "effort",
    "attendance",
    "hours_worked",
    "availability",
    "diligence",
    "quality",
    "worth",
    "personality",
    "sentiment",
    "burnout",
    "surveillance",
    "bus_factor",
    "individual_output",
)

_CAMEL = "(?=[A-Z])"
_START = f"(?:^|[._-]|[a-z0-9]{_CAMEL})"
_END = "(?:$|[._-])"


def _any_case(value: str) -> str:
    return "".join(f"[{char.lower()}{char.upper()}]" for char in value)


def _core(term: str, *, lowercase_final: bool = False) -> str:
    parts = [_any_case(part) for part in term.split("_")]
    if lowercase_final:
        last = term.split("_")[-1]
        parts[-1] = _any_case(last[:-1]) + last[-1]
    return f"(?:[._-]+|{_CAMEL})".join(parts)


def _token(term: str) -> str:
    camel = _core(term, lowercase_final=True)
    return f"(?:{_START}{_core(term)}{_END}|{_START}{camel}{_CAMEL})"


def _prefix(term: str, *allowed_endings: str) -> str:
    allowed = f"(?!{'|'.join(map(_any_case, allowed_endings))})" if allowed_endings else ""
    return f"{_START}{_core(term)}{allowed}[A-Za-z0-9]*{_END}"


def _any_of(terms: Sequence[str]) -> str:
    return f"(?:{'|'.join(map(_core, terms))})"


_REFUSED = "|".join(
    (
        *map(_token, CONSTRUCT_TERMS),
        *map(_token, PERSON_TERMS),
        *map(_prefix, PERSON_PREFIXES),
        _prefix("author", "ization", "itative"),
        _prefix("authors"),
        _prefix("engineer", "ing"),
        _prefix("engineers"),
        f"{_START}{_any_of((*CONSTRUCT_TERMS, *PERSON_TERMS))}{_any_of(JOINED_SUFFIXES)}{_END}",
        _prefix("productiv"),
        *map(_token, PERFORMANCE_TERMS),
    )
)
FEATURE_CODE_PATTERN = f"^(?!.*(?:{_REFUSED}))[A-Za-z][A-Za-z0-9_.-]{{0,95}}$"
_FEATURE_CODE = re.compile(FEATURE_CODE_PATTERN)


def is_system_name(value: str) -> bool:
    """Whether the product accepts this as a feature identifier or a unit code."""
    return _FEATURE_CODE.fullmatch(value) is not None
