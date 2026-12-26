import json
from pathlib import Path

import pytest

from developer_lens_lab.contracts.research_pack_units import diagnose_research_pack_units
from developer_lens_lab.validation import validate_research_pack

FIXTURE = (
    Path(__file__).resolve().parents[1]
    / "vendor/developer-lens/research-pack/v1/invented.fixture.json"
)


def test_invented_and_empty_registries_are_clean(tmp_path: Path) -> None:
    raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert diagnose_research_pack_units(validate_research_pack(FIXTURE)) == []
    target = tmp_path / "pack.json"
    target.write_text(json.dumps({**raw, "feature_registry": []}), encoding="utf-8")
    assert diagnose_research_pack_units(validate_research_pack(target)) == []


@pytest.mark.parametrize("kind", ["count", "duration_hours", "ratio", "category", "boolean"])
def test_profile_matrix_is_advisory_and_ordered(kind: str, tmp_path: Path) -> None:
    raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
    units = ("count", "synthetic_index", "hours", "COUNT", "constructor")
    profile = ("count", "ratio", None, None, None)
    original = raw["feature_registry"][0]
    raw["feature_registry"] = [
        {**original, "feature_id": f"DL.WEEK.UNIT_{i}.v1", "value_kind": kind, "unit_code": unit}
        for i, unit in enumerate(units)
    ]
    target = tmp_path / "pack.json"
    target.write_text(json.dumps(raw), encoding="utf-8")
    pack = validate_research_pack(target)
    before = pack.model_dump_json()
    assert diagnose_research_pack_units(pack) == [
        {
            "code": "unit_not_profiled" if expected is None else "unit_kind_mismatch",
            "path": f"/feature_registry/{i}/unit_code",
            "expected_kind": expected,
        }
        for i, expected in enumerate(profile)
        if kind != expected
    ]
    assert pack.model_dump_json() == before
