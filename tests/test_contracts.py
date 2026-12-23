from __future__ import annotations

import json
import re
from collections.abc import Callable
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from developer_lens_lab.contracts import EvaluationBundle, ResearchPack
from developer_lens_lab.contracts.common import UTC_PATTERN
from developer_lens_lab.contracts.refused_names import FEATURE_CODE_PATTERN
from developer_lens_lab.contracts.research_pack import FEATURE_ID_PATTERN

from .factories import evaluation_bundle, research_pack


def test_strict_contracts_accept_invented_examples() -> None:
    pack = ResearchPack.model_validate_json(json.dumps(research_pack()))
    bundle = EvaluationBundle.model_validate_json(json.dumps(evaluation_bundle()))

    assert pack.relations.repository_week.state == "intentionally_omitted"
    assert bundle.decision.outcome == "benchmarked"


def test_research_pack_rejects_unknown_fields_and_non_z_timestamps() -> None:
    extra = research_pack()
    extra["repository_name"] = "invented-but-still-prohibited"
    with pytest.raises(ValidationError):
        ResearchPack.model_validate_json(json.dumps(extra))

    offset = research_pack()
    offset["generated_at"] = "2026-08-06T13:00:00+01:00"
    with pytest.raises(ValidationError, match="pattern"):
        ResearchPack.model_validate_json(json.dumps(offset))

    schema = ResearchPack.model_json_schema(mode="validation")
    assert schema["properties"]["generated_at"]["pattern"] == UTC_PATTERN
    assert schema["$defs"]["TimeWindow"]["properties"]["start"]["pattern"] == UTC_PATTERN
    assert schema["$defs"]["RelationDescriptor"]["allOf"]

    person_feature = research_pack()
    person_feature["feature_registry"][0]["feature_id"] = "DL.PERSON.PRODUCTIVITY.v1"
    with pytest.raises(ValidationError, match="person-scoring"):
        ResearchPack.model_validate_json(json.dumps(person_feature))

    for feature_id in (
        "DL.DEVELOPER.OUTPUT.v1",
        "DL.CONTRIBUTOR.RANK.v1",
        "DL.REVIEWER.RESPONSE_HOURS.v1",
        "DL.WEEK.HOURS.WORKED.v1",
        "DL.WEEK.BUS-FACTOR.v1",
    ):
        prohibited = research_pack()
        prohibited["feature_registry"][0]["feature_id"] = feature_id
        with pytest.raises(ValidationError, match="person-scoring"):
            ResearchPack.model_validate_json(json.dumps(prohibited))

    authorization_state = research_pack()
    authorization_state["feature_registry"][0]["feature_id"] = "DL.WEEK.AUTHORIZATION_STATE.v1"
    parsed_authorization = ResearchPack.model_validate_json(json.dumps(authorization_state))
    assert parsed_authorization.feature_registry[0].feature_id == "DL.WEEK.AUTHORIZATION_STATE.v1"

    missing_no_person = research_pack()
    missing_no_person["feature_registry"][0]["prohibited_interpretation_codes"] = [
        "NOT_PRODUCTIVITY",
        "NOT_EFFORT",
    ]
    with pytest.raises(ValidationError, match="NOT_PERSON_MEASURE"):
        ResearchPack.model_validate_json(json.dumps(missing_no_person))

    unknown_code = research_pack()
    unknown_code["feature_registry"][0]["prohibited_interpretation_codes"] = [
        "NOT_PERSON_MEASURE",
        "ALLOW_PERSON_RANKING",
    ]
    with pytest.raises(ValidationError):
        ResearchPack.model_validate_json(json.dumps(unknown_code))

    c1_midday = research_pack(classification="C1", generated_at="2026-08-03T12:00:00Z")
    with pytest.raises(ValidationError, match="UTC Monday"):
        ResearchPack.model_validate_json(json.dumps(c1_midday))
    c1_monday = research_pack(classification="C1", generated_at="2026-08-03T00:00:00Z")
    assert ResearchPack.model_validate_json(json.dumps(c1_monday)).classification == "C1"

    integral_json_numbers = research_pack()
    integral_json_numbers["relations"]["repository_week"] = {
        "state": "present",
        "schema_id": "developer-lens.repository-week.v1",
        "row_count": 1.0,
        "artifact": {
            "sha256": "sha256:" + "e" * 64,
            "size_bytes": 1.0,
            "media_type": "application/x-parquet",
        },
        "reason_code": None,
    }
    integral_json_numbers["relations"]["coverage"] = _present("developer-lens.coverage.v1", "c")
    parsed = ResearchPack.model_validate_json(json.dumps(integral_json_numbers))
    assert parsed.relations.repository_week.row_count == 1


def test_research_pack_rejects_plural_person_performance_terms() -> None:
    for feature_id in (
        "DL.AUTHORS.COUNT.v1",
        "DL.DEVELOPERS.RANK.v1",
        "DL.REVIEWERS.LATENCY.v1",
        "DL.PERSONS.TOTAL.v1",
        "DL.WEEK.EFFORTS.v1",
        "DL.ENGINEERS.OUTPUT.v1",
        "DL.SENIORITIES.COUNT.v1",
        "DL.AVAILABILITIES.RATIO.v1",
        "DL.QUALITIES.SCORE.v1",
        "DL.PERSONALITIES.COUNT.v1",
    ):
        prohibited = research_pack()
        prohibited["feature_registry"][0]["feature_id"] = feature_id
        with pytest.raises(ValidationError, match="person-scoring"):
            ResearchPack.model_validate_json(json.dumps(prohibited))
        assert re.fullmatch(FEATURE_ID_PATTERN, feature_id) is None

    for feature_id in (
        "DL.WEEK.AUTHORIZATION_STATE.v1",
        "DL.WEEK.STATUS.v1",
    ):
        allowed = research_pack()
        allowed["feature_registry"][0]["feature_id"] = feature_id
        parsed_allowed = ResearchPack.model_validate_json(json.dumps(allowed))
        assert parsed_allowed.feature_registry[0].feature_id == feature_id
        assert re.fullmatch(FEATURE_ID_PATTERN, feature_id) is not None


def test_research_pack_refuses_every_name_the_product_refuses() -> None:
    schema = json.loads(
        Path("vendor/developer-lens/research-pack/v1/schema.json").read_text(encoding="utf-8")
    )
    feature = schema["properties"]["feature_registry"]["items"]["properties"]
    assert feature["feature_id"]["pattern"] == FEATURE_CODE_PATTERN
    assert feature["unit_code"]["pattern"] == FEATURE_CODE_PATTERN

    for field, refused, accepted in (
        (
            "feature_id",
            ("DL.REPO.HEALTH.SCORE.v1", "DL.developerOutput.v1", "DL.REPO.HEALTHSCORE.v1"),
            ("DL.WEEK.CHANGE_COUNT.v1", "DL.WEEK.AUTHORIZATION_STATE.v1", "DL.WEEK.ENGINEERING.v1"),
        ),
        (
            "unit_code",
            ("developer", "developers", "authorId", "score", "productivity"),
            ("count", "hours", "synthetic_index", "authorization"),
        ),
    ):
        for name in refused:
            pack = research_pack()
            pack["feature_registry"][0][field] = name
            with pytest.raises(ValidationError, match="person-scoring"):
                ResearchPack.model_validate_json(json.dumps(pack))
        for name in accepted:
            pack = research_pack()
            pack["feature_registry"][0][field] = name
            ResearchPack.model_validate_json(json.dumps(pack))


def test_consumer_schema_rejects_person_productivity_feature_standalone() -> None:
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads(Path("schemas/research-pack/v1/consumer.schema.json").read_text())
    interpretation_codes = schema["$defs"]["FeatureDefinition"]["properties"][
        "prohibited_interpretation_codes"
    ]
    assert interpretation_codes["items"]["enum"] == [
        "NOT_PERSON_MEASURE",
        "NOT_PRODUCTIVITY",
        "NOT_EFFORT",
    ]
    assert interpretation_codes["contains"] == {"const": "NOT_PERSON_MEASURE"}
    assert schema["allOf"][0]["if"]["properties"]["classification"] == {"const": "C1"}
    assert schema["allOf"][0]["then"]["properties"]["generated_at"]["pattern"].endswith(
        "T00:00:00Z$"
    )
    invalid = research_pack()
    invalid["feature_registry"][0]["feature_id"] = "DL.PERSON.PRODUCTIVITY.v1"
    errors = list(jsonschema.Draft202012Validator(schema).iter_errors(invalid))
    assert errors

    missing_no_person = research_pack()
    missing_no_person["feature_registry"][0]["prohibited_interpretation_codes"] = [
        "NOT_PRODUCTIVITY",
        "NOT_EFFORT",
    ]
    assert list(jsonschema.Draft202012Validator(schema).iter_errors(missing_no_person))

    c1_midday = research_pack(classification="C1", generated_at="2026-08-03T12:00:00Z")
    assert list(jsonschema.Draft202012Validator(schema).iter_errors(c1_midday))


def test_generated_schemas_enforce_json_integer_bounds() -> None:
    jsonschema = pytest.importorskip("jsonschema")
    research_schema = json.loads(Path("schemas/research-pack/v1/consumer.schema.json").read_text())
    artifact_size = research_schema["$defs"]["ArtifactRef"]["properties"]["size_bytes"]
    row_count = research_schema["$defs"]["RelationDescriptor"]["properties"]["row_count"]
    assert artifact_size["minimum"] == 0
    assert artifact_size["maximum"] == 10_000_000_000
    assert row_count["anyOf"][0]["minimum"] == 0
    assert row_count["anyOf"][0]["maximum"] == 100_000_000

    negative = research_pack()
    negative["relations"]["repository_week"] = {
        "state": "present",
        "schema_id": "developer-lens.repository-week.v1",
        "row_count": -1,
        "artifact": {
            "sha256": "sha256:" + "e" * 64,
            "size_bytes": -1,
            "media_type": "application/x-parquet",
        },
        "reason_code": None,
    }
    assert list(jsonschema.Draft202012Validator(research_schema).iter_errors(negative))

    evaluation_schema = json.loads(Path("schemas/evaluation-bundle/v1/schema.json").read_text())
    evaluation_artifact_size = evaluation_schema["$defs"]["ArtifactRef"]["properties"]["size_bytes"]
    assert evaluation_artifact_size["minimum"] == 0
    assert evaluation_artifact_size["maximum"] == 10_000_000_000


def test_missing_relation_cannot_be_encoded_as_zero() -> None:
    invalid = research_pack()
    invalid["relations"]["repository_week"] = {
        "state": "absent",
        "schema_id": None,
        "row_count": 0,
        "artifact": None,
        "reason_code": "NO_OBSERVATION",
    }
    with pytest.raises(ValidationError, match="no schema, count, or artifact"):
        ResearchPack.model_validate_json(json.dumps(invalid))

    missing_null = research_pack()
    del missing_null["relations"]["repository_week"]["row_count"]
    with pytest.raises(ValidationError, match="Field required"):
        ResearchPack.model_validate_json(json.dumps(missing_null))


def test_evaluation_bundle_rejects_ship_and_split_leakage() -> None:
    ship = evaluation_bundle()
    ship["decision"]["outcome"] = "ship"
    with pytest.raises(ValidationError):
        EvaluationBundle.model_validate_json(json.dumps(ship))

    leaked = deepcopy(evaluation_bundle())
    leaked["split_manifest"]["test"]["system_aliases"] = ["system_train"]
    with pytest.raises(ValidationError, match="must be disjoint"):
        EvaluationBundle.model_validate_json(json.dumps(leaked))


def test_failed_leakage_and_shared_model_ids_block_benchmarked_decision() -> None:
    leakage = evaluation_bundle()
    leakage["leakage"][0]["outcome"] = "fail"
    with pytest.raises(ValidationError, match="failed leakage"):
        EvaluationBundle.model_validate_json(json.dumps(leakage))

    shared_id = evaluation_bundle()
    shared_id["candidate_model_card"]["model_id"] = "model_baseline"
    shared_id["candidate_results"]["model_id"] = "model_baseline"
    with pytest.raises(ValidationError, match="model_id values must differ"):
        EvaluationBundle.model_validate_json(json.dumps(shared_id))


def _present(schema_id: str, digest: str, *, rows: int = 1, size: int = 1) -> dict[str, object]:
    return {
        "state": "present",
        "schema_id": schema_id,
        "row_count": rows,
        "artifact": {
            "sha256": "sha256:" + digest * 64,
            "size_bytes": size,
            "media_type": "application/x-parquet",
        },
        "reason_code": None,
    }


def _c1_pack() -> dict[str, Any]:
    pack = research_pack(classification="C1", generated_at="2026-08-03T00:00:00Z")
    for item in pack["temporal_availability"].values():
        item["window"] = {"start": "2024-08-05T00:00:00Z", "end": "2026-08-03T00:00:00Z"}
    return pack


def _set_window(name: str, boundary: str, value: str) -> Callable[[dict[str, Any]], None]:
    def change(pack: dict[str, Any]) -> None:
        pack["temporal_availability"][name]["window"][boundary] = value

    return change


def _set_relations(**relations: dict[str, object]) -> Callable[[dict[str, Any]], None]:
    return lambda pack: pack["relations"].update(relations)


WEEK_ROWS = _present("developer-lens.repository-week.v1", "b")


# The product runs the same cases in shared/researchPack.test.ts; change both together.
@pytest.mark.parametrize(
    ("message", "change"),
    [
        (
            "may not end after generated_at",
            _set_window("feature", "end", "2026-08-10T00:00:00Z"),
        ),
        ("UTC Monday starts", _set_window("event", "start", "2024-08-06T00:00:00Z")),
        ("36 UTC calendar months", _set_window("collection", "start", "2023-07-31T00:00:00Z")),
        ("nonempty present coverage", _set_relations(repository_week=WEEK_ROWS)),
        (
            "nonempty present coverage",
            _set_relations(
                repository_week=WEEK_ROWS,
                coverage=_present("developer-lens.coverage.v1", "c", rows=0),
            ),
        ),
        (
            "must not be empty",
            _set_relations(coverage=_present("developer-lens.coverage.v1", "c", size=0)),
        ),
    ],
)
def test_research_pack_rejects_what_the_producer_rejects(
    message: str, change: Callable[[dict[str, Any]], None]
) -> None:
    pack = _c1_pack()
    ResearchPack.model_validate_json(json.dumps(pack))
    change(pack)
    with pytest.raises(ValidationError, match=message):
        ResearchPack.model_validate_json(json.dumps(pack))


def test_research_pack_lets_an_invented_c0_timeline_run_past_its_date() -> None:
    # The frozen WB-C1 benchmark does this: its series run beyond the logical run date.
    pack = research_pack()
    pack["temporal_availability"]["event"]["window"]["end"] = "2030-01-07T00:00:00Z"
    ResearchPack.model_validate_json(json.dumps(pack))
