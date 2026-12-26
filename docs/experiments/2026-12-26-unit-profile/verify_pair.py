"""Re-run the private cross-repository proof. Use a Python env with the lab dependencies."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
import subprocess
import sys
import tempfile

from jsonschema import Draft202012Validator


def main() -> None:
    product, lab = (Path(arg).resolve() for arg in sys.argv[1:])
    sys.path.insert(0, str(lab / "src"))
    from developer_lens_lab.contracts.research_pack_units import diagnose_research_pack_units
    from developer_lens_lab.validation import validate_research_pack
    from developer_lens_lab.artifacts import ArtifactStore
    from developer_lens_lab.contracts import ArtifactRef, ResearchPack
    from developer_lens_lab.wbc1.runner import run_benchmark

    fixture_path = product / "research-contracts/research-pack/v1/invented.fixture.json"
    original = json.loads(fixture_path.read_text("utf-8"))
    product_schema = json.loads(fixture_path.with_name("schema.json").read_text("utf-8"))
    vendor = lab / "vendor/developer-lens/research-pack/v1"
    lab_schema = json.loads((vendor / "schema.json").read_text("utf-8"))
    vendor_pack = ResearchPack.model_validate_json((vendor / "invented.fixture.json").read_bytes())
    # Run from an unmodified base snapshot so the normal clean-tree/custody gates stay active.
    with tempfile.TemporaryDirectory() as tmp:
        clean = Path(tmp) / "lab-baseline"
        subprocess.run(["git", "clone", "--quiet", "--shared", "--no-checkout", str(lab), str(clean)],
                       check=True)
        subprocess.run(["git", "-C", str(clean), "checkout", "--quiet", "--detach",
                        "a9250fcc889af3df4552c702a940b8d41492cc83"], check=True)
        artifacts = Path(tmp) / "artifacts"
        result = run_benchmark(root=clean, artifact_root=artifacts, run_id="unit_profile_probe",
                               smoke=True)
        manifest = json.loads(result.manifest_path.read_text("utf-8"))
        wb = json.loads(ArtifactStore(artifacts).get_bytes(
            result.scope, ArtifactRef.model_validate(manifest["research_pack"])))
    assert [(f["value_kind"], f["unit_code"]) for f in wb["feature_registry"]] == [
        ("ratio", "synthetic_index")
    ]
    original_registry = original["feature_registry"]
    assert [(f["value_kind"], f["unit_code"]) for f in original_registry] == [("count", "count")]

    matrix: list[dict] = []
    expected: list[dict] = []
    for kind in ["count", "duration_hours", "ratio", "category", "boolean"]:
        for unit, required_kind in [
            ("count", "count"), ("synthetic_index", "ratio"),
            ("hours", None), ("COUNT", None), ("constructor", None),
        ]:
            i = len(matrix)
            matrix.append(dict(original_registry[0], feature_id=f"DL.WEEK.UNIT_{i}.v1",
                               value_kind=kind, unit_code=unit))
            if kind != required_kind:
                expected.append({
                    "code": "unit_not_profiled" if required_kind is None else "unit_kind_mismatch",
                    "path": f"/feature_registry/{i}/unit_code", "expected_kind": required_kind,
                })

    cases = [original, vendor_pack.model_dump(mode="json"), wb,
             {**original, "feature_registry": []}, {**original, "feature_registry": matrix}]
    cases.extend({**original, "feature_registry": [f]} for f in matrix)
    node_program = """
import {readFileSync} from 'node:fs';
import {ResearchPackSchema} from './shared/researchPack.ts';
import {diagnoseResearchPackUnits} from './shared/researchPackUnits.ts';
const packs=JSON.parse(readFileSync(0,'utf8'));
console.log(JSON.stringify(packs.map(raw => {
  const pack=ResearchPackSchema.parse(raw);
  const bytes=JSON.stringify(pack);
  const reports=diagnoseResearchPackUnits(pack);
  if (JSON.stringify(pack)!==bytes) throw Error('mutated a pack');
  return reports;
})));
"""
    proc = subprocess.run(
        ["node", "--import", "tsx", "--input-type=module", "-e", node_program],
        input=json.dumps(cases), text=True, capture_output=True, cwd=product, check=False,
    )
    if proc.returncode:
        raise SystemExit(proc.stderr)
    product_reports = json.loads(proc.stdout)
    lab_reports = []
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "pack.json"
        for pack in cases:
            for schema in [product_schema, lab_schema]:
                Draft202012Validator(schema).validate(pack)
            path.write_text(json.dumps(pack), encoding="utf-8")
            admitted = validate_research_pack(path)
            before = admitted.model_dump_json()
            lab_reports.append(diagnose_research_pack_units(admitted))
            assert admitted.model_dump_json() == before
    expected_singles = [
        [{**issue, "path": "/feature_registry/0/unit_code"} for issue in expected
         if issue["path"] == f"/feature_registry/{i}/unit_code"] for i in range(len(matrix))
    ]
    assert product_reports == lab_reports == [[], [], [], [], expected, *expected_singles], (
        product_reports, lab_reports
    )
    counts = Counter(e["code"] for e in expected)
    print(json.dumps({
        "product_main": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=product, text=True).strip(),
        "lab_main": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=lab, text=True).strip(),
        "baseline_runtime_matrix_admitted": {"product": 25, "lab": 25},
        "standalone_schema_matrix_admitted": {"product": 25, "lab_vendor": 25},
        "advisory_each": {"anchored_match": len(matrix)-len(expected), **counts},
        "mixed_registry_exact_diagnostic_parity": True,
        "original_product_fixture": "no diagnostics",
        "original_lab_vendor_fixture": "no diagnostics",
        "actual_WB_C1_smoke_manifest": "no diagnostics",
        "empty_registry": "no diagnostics",
    }, indent=2))


if __name__ == "__main__":
    main()
