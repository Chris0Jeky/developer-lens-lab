"""Advisory unit profile for a validated v1 pack. It is not a validation gate."""

from typing import Final, Literal, TypedDict

from .research_pack import ResearchPack

_KnownKind = Literal["count", "ratio"]


class FeatureUnitDiagnostic(TypedDict):
    code: Literal["unit_kind_mismatch", "unit_not_profiled"]
    path: str
    expected_kind: _KnownKind | None


# Only the pairs emitted by the two invented producers; codes are case-sensitive.
_OBSERVED_UNITS: Final[dict[str, _KnownKind]] = {"count": "count", "synthetic_index": "ratio"}


def diagnose_research_pack_units(pack: ResearchPack) -> list[FeatureUnitDiagnostic]:
    """Return path-stable findings in registry order without changing pack admission."""
    diagnostics: list[FeatureUnitDiagnostic] = []
    for index, feature in enumerate(pack.feature_registry):
        expected = _OBSERVED_UNITS.get(feature.unit_code)
        if expected != feature.value_kind:
            diagnostics.append(
                {
                    "code": "unit_not_profiled" if expected is None else "unit_kind_mismatch",
                    "path": f"/feature_registry/{index}/unit_code",
                    "expected_kind": expected,
                }
            )
    return diagnostics
