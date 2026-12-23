# pyright: reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownVariableType=false
from __future__ import annotations

import json
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from typer.testing import CliRunner

from developer_lens_lab.artifacts import ArtifactStore
from developer_lens_lab.cli import app
from developer_lens_lab.contracts import ResearchPack
from developer_lens_lab.validation import (
    MAX_MANIFEST_BYTES,
    ManifestError,
    assert_path_free_manifest,
    profile_research_pack,
    validate_pack_artifacts,
    validate_research_pack,
)

from .factories import evaluation_bundle, research_pack, stored_coverage


def _repository_week_parquet() -> bytes:
    table = pa.table(
        {
            "repository_alias": ["system_a"],
            "week_start": ["2025-01-06T00:00:00Z"],
            "metric_code": ["DL.WEEK.CHANGE_COUNT.v1"],
            "value": [3.0],
            "coverage_id": ["coverage_a"],
        }
    )
    sink = pa.BufferOutputStream()
    pq.write_table(table, sink)
    return sink.getvalue().to_pybytes()


def test_pack_artifact_validation_and_profile_preserve_states(tmp_path: Path) -> None:
    store = ArtifactStore(tmp_path / ".dllab")
    payload = _repository_week_parquet()
    reference = store.put_bytes("pack_demo", payload, "application/x-parquet")
    descriptor = {
        "state": "present",
        "schema_id": "developer-lens.repository-week.v1",
        "row_count": 1,
        "artifact": reference.model_dump(mode="json"),
        "reason_code": None,
    }
    pack = ResearchPack.model_validate_json(
        json.dumps(research_pack(descriptor, coverage=stored_coverage(store)))
    )

    validate_pack_artifacts(pack, store)
    profile = profile_research_pack(pack)
    assert profile["relations"] == {"intentionally_omitted": 5, "present": 2}
    assert profile["present_rows"] == 2


def test_manifest_path_filter_and_read_only_cli(tmp_path: Path) -> None:
    with pytest.raises(ManifestError, match="local path"):
        assert_path_free_manifest({"note": "C:\\Users\\someone\\private"})
    with pytest.raises(ManifestError, match="local path"):
        assert_path_free_manifest({"note": "\\\\server\\share\\private"})

    manifest = tmp_path / "pack.json"
    manifest.write_text(json.dumps(research_pack()), encoding="utf-8")
    result = CliRunner().invoke(app, ["pack", "validate", str(manifest)])
    profile = CliRunner().invoke(app, ["pack", "profile", str(manifest)])

    assert result.exit_code == 0, result.output
    assert profile.exit_code == 0, profile.output
    assert '"intentionally_omitted": 7' in profile.output
    assert not (tmp_path / ".dllab").exists()

    bundle_manifest = tmp_path / "bundle.json"
    bundle_manifest.write_text(json.dumps(evaluation_bundle()), encoding="utf-8")
    bundle = CliRunner().invoke(app, ["bundle", "validate", str(bundle_manifest)])
    assert bundle.exit_code == 0, bundle.output


@pytest.mark.parametrize(
    "value",
    [
        r"\Users\x\secret",
        r"\tmp",
        r"C:Users\x",
        r"d:tmp/y",
        r"..",
        r"a/..",
        r"a\..",
    ],
)
def test_manifest_path_filter_refuses_rooted_drive_relative_and_bare_parent(value: str) -> None:
    with pytest.raises(ManifestError, match="local path"):
        assert_path_free_manifest({"note": value})


@pytest.mark.parametrize(
    "value",
    [
        " /etc/passwd",
        "\tC:/Users/x",
        r" \Users\x",
        " ..",
        "\n~/secrets",
        "a/.. ",
    ],
)
def test_manifest_path_filter_refuses_surrounding_whitespace(value: str) -> None:
    with pytest.raises(ManifestError, match="local path"):
        assert_path_free_manifest({"note": value})


def test_manifest_path_filter_accepts_padded_plain_text() -> None:
    assert_path_free_manifest({"note": "  plain text  "})


@pytest.mark.parametrize(
    "value",
    [
        "C:secret",
        "C:.",
        "C:..",
        "a:b",
        "x: y",
    ],
)
def test_manifest_path_filter_refuses_letter_colon_prefix(value: str) -> None:
    with pytest.raises(ManifestError, match="local path"):
        assert_path_free_manifest({"note": value})


@pytest.mark.parametrize(
    "value",
    [
        "2026-09-24T00:00:00Z",
        "DL.WEEK.CHANGE_COUNT.v1",
        "v1..v2",
        "ratio 3:1",
        "sha256:0123abcd",
    ],
)
def test_manifest_path_filter_accepts_plain_text(value: str) -> None:
    assert_path_free_manifest({"note": value})


def test_cli_sanitizes_unknown_input_and_malformed_parquet(tmp_path: Path) -> None:
    secret = "invented-sensitive-value"
    unknown = research_pack()
    unknown["unexpected"] = secret
    unknown_manifest = tmp_path / "unknown.json"
    unknown_manifest.write_text(json.dumps(unknown), encoding="utf-8")
    unknown_result = CliRunner().invoke(app, ["pack", "validate", str(unknown_manifest)])
    assert unknown_result.exit_code == 1
    assert secret not in unknown_result.output

    store_root = tmp_path / ".dllab"
    store = ArtifactStore(store_root)
    reference = store.put_bytes("pack_demo", b"not parquet", "application/x-parquet")
    descriptor = {
        "state": "present",
        "schema_id": "developer-lens.repository-week.v1",
        "row_count": 1,
        "artifact": reference.model_dump(mode="json"),
        "reason_code": None,
    }
    malformed_manifest = tmp_path / "malformed.json"
    malformed_manifest.write_text(
        json.dumps(research_pack(descriptor, coverage=stored_coverage(store))), encoding="utf-8"
    )
    malformed = CliRunner().invoke(
        app,
        ["pack", "validate", str(malformed_manifest), "--artifact-root", str(store_root)],
    )
    assert malformed.exit_code == 1
    assert "ERROR: relation repository_week is not valid Parquet" in malformed.output


def test_load_json_rejects_oversize_manifest(tmp_path: Path) -> None:
    base = '{"note": "plain text"}'
    padding = " " * (MAX_MANIFEST_BYTES + 1 - len(base.encode("utf-8")))
    manifest = tmp_path / "oversize.json"
    manifest.write_text(base + padding, encoding="utf-8")
    assert manifest.stat().st_size == MAX_MANIFEST_BYTES + 1
    with pytest.raises(ManifestError, match=str(MAX_MANIFEST_BYTES)):
        validate_research_pack(manifest)
