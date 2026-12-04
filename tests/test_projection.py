from __future__ import annotations

import json
import shutil
from pathlib import Path

from evidence_gate.completeness import check_completeness
from evidence_gate.projection import project_github_run
from evidence_gate.scope import write_scope_bundle
from evidence_gate.types import ScopeBundle


def write_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def make_raw_evidence(tmp_path: Path) -> Path:
    raw_dir = tmp_path / "raw_evidence"
    write_json(
        raw_dir / "github/workflow_run.json",
        {
            "id": 1001,
            "head_sha": "abc123",
            "run_attempt": 2,
            "created_at": "2026-05-06T11:58:00Z",
            "updated_at": "2026-05-06T11:59:00Z",
        },
    )
    write_json(
        raw_dir / "github/pull_request.json",
        {
            "number": 42,
            "head": {"sha": "abc123"},
            "created_at": "2026-05-06T11:57:00Z",
            "updated_at": "2026-05-06T11:59:30Z",
        },
    )
    write_json(raw_dir / "github/commit.json", {"sha": "abc123"})
    write_json(
        raw_dir / "capture_manifest.json",
        {"claim_time_utc": "2026-05-06T12:00:00Z"},
    )
    return raw_dir


def load_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def test_project_github_run_writes_projected_files(tmp_path: Path) -> None:
    raw_dir = make_raw_evidence(tmp_path)
    output_dir = tmp_path / "projected_evidence"

    result = project_github_run(
        raw_dir,
        output_dir,
        declared_claims=["workflow.same_head_sha_preserved"],
    )

    assert (output_dir / "projected_facts.json").is_file()
    assert (output_dir / "supported_claims.json").is_file()
    assert (output_dir / "anchor_refs.json").is_file()
    assert (output_dir / "attempt_index.json").is_file()
    assert (output_dir / "event_timestamps.json").is_file()
    assert (output_dir / "projection_manifest.json").is_file()
    assert (output_dir / "projection_hash_manifest.sha256").is_file()
    assert len(result.projected_files) == 7


def test_project_github_run_preserves_declared_claims(tmp_path: Path) -> None:
    raw_dir = make_raw_evidence(tmp_path)
    output_dir = tmp_path / "projected_evidence"

    project_github_run(raw_dir, output_dir, declared_claims=["claim.one", "claim.two"])

    supported_claims = load_json(output_dir / "supported_claims.json")
    assert supported_claims["supported_claims"] == ["claim.one", "claim.two"]


def test_project_github_run_records_projection_lineage(tmp_path: Path) -> None:
    raw_dir = make_raw_evidence(tmp_path)
    output_dir = tmp_path / "projected_evidence"

    result = project_github_run(raw_dir, output_dir, declared_claims=["claim.one"])
    manifest = load_json(output_dir / "projection_manifest.json")

    assert result.projection_lineage
    assert "projection_lineage" in manifest
    lineage = manifest["projection_lineage"]
    assert isinstance(lineage, list)
    first = lineage[0]
    assert isinstance(first, dict)
    assert first["source_paths"][0] == "raw_evidence/github/workflow_run.json"
    assert first["projected_file"].startswith("projected_evidence/")


def test_project_github_run_uses_per_file_lineage(tmp_path: Path) -> None:
    raw_dir = make_raw_evidence(tmp_path)
    output_dir = tmp_path / "projected_evidence"

    project_github_run(raw_dir, output_dir, declared_claims=["claim.one"])
    manifest = load_json(output_dir / "projection_manifest.json")
    lineage = manifest["projection_lineage"]
    assert isinstance(lineage, list)
    by_file = {
        Path(entry["projected_file"]).name: entry["source_paths"]
        for entry in lineage
        if isinstance(entry, dict)
    }

    assert len(by_file["attempt_index.json"]) == 1
    assert by_file["attempt_index.json"][0].endswith(
        "raw_evidence/github/workflow_run.json"
    )
    assert len(by_file["supported_claims.json"]) == 2
    assert all("commit.json" not in path for path in by_file["supported_claims.json"])
    assert len(by_file["projected_facts.json"]) == 3


def test_project_github_run_writes_hash_manifest(tmp_path: Path) -> None:
    raw_dir = make_raw_evidence(tmp_path)
    output_dir = tmp_path / "projected_evidence"

    project_github_run(raw_dir, output_dir, declared_claims=["claim.one"])
    manifest = (output_dir / "projection_hash_manifest.sha256").read_text(
        encoding="utf-8"
    )

    assert "projected_facts.json" in manifest
    assert "projection_manifest.json" in manifest
    assert "projection_hash_manifest.sha256" not in manifest


def test_project_github_run_writes_root_lineage_for_run_bundle(tmp_path: Path) -> None:
    run_dir = tmp_path / "run"
    raw_dir = make_raw_evidence(run_dir)
    output_dir = run_dir / "projected_evidence"

    project_github_run(raw_dir, output_dir, declared_claims=["claim.one"])
    lineage = load_json(run_dir / "lineage_manifest.json")

    assert lineage["source_sha"] == "abc123"
    assert "projection_lineage" in lineage


def test_project_github_run_relative_lineage_survives_bundle_move(
    tmp_path: Path,
) -> None:
    run_dir = tmp_path / "original" / "run"
    raw_dir = make_raw_evidence(run_dir)
    output_dir = run_dir / "projected_evidence"
    _write_required_root_metadata(run_dir)

    project_github_run(raw_dir, output_dir, declared_claims=["claim.one"])
    write_scope_bundle(
        ScopeBundle(
            owned_scope=[
                "repo:public/example",
                "workflow_run:1001",
                "source_sha:abc123",
            ],
            boundary_limits=["does not claim deployment correctness"],
            honesty_credits=["limited to reviewed workflow run"],
        ),
        output_dir,
    )

    moved_run = tmp_path / "moved" / "run"
    moved_run.parent.mkdir()
    shutil.move(str(run_dir), moved_run)

    report = check_completeness(moved_run)

    assert report.completeness_verdict == "complete"


def test_project_github_run_raises_for_missing_raw_file(tmp_path: Path) -> None:
    raw_dir = make_raw_evidence(tmp_path)
    (raw_dir / "github/commit.json").unlink()

    try:
        project_github_run(raw_dir, tmp_path / "projected", declared_claims=[])
    except FileNotFoundError as exc:
        assert "commit.json" in str(exc)
    else:
        raise AssertionError("expected missing raw evidence to fail")


def test_project_github_run_raises_without_claim_time(tmp_path: Path) -> None:
    raw_dir = make_raw_evidence(tmp_path)
    write_json(raw_dir / "capture_manifest.json", {})

    try:
        project_github_run(raw_dir, tmp_path / "projected", declared_claims=[])
    except ValueError as exc:
        assert "claim_time_utc" in str(exc)
    else:
        raise AssertionError("expected missing claim_time_utc to fail")


def test_project_github_run_cleans_partial_output_on_write_failure(
    tmp_path: Path,
    monkeypatch,
) -> None:
    raw_dir = make_raw_evidence(tmp_path)
    output_dir = tmp_path / "projected_evidence"
    calls = 0

    from evidence_gate import projection

    original_write_json = projection._write_json

    def fail_after_first_write(path: Path, payload: dict[str, object]) -> None:
        nonlocal calls
        calls += 1
        if calls > 1:
            raise OSError("simulated write failure")
        original_write_json(path, payload)

    monkeypatch.setattr(projection, "_write_json", fail_after_first_write)

    try:
        project_github_run(raw_dir, output_dir, declared_claims=["claim.one"])
    except OSError as exc:
        assert "simulated write failure" in str(exc)
    else:
        raise AssertionError("expected simulated write failure")

    assert not output_dir.exists()
    assert not (tmp_path / "projected_evidence.partial").exists()


def _write_required_root_metadata(run_dir: Path) -> None:
    write_json(
        run_dir / "current_claim.json",
        {
            "claim_sha": "abc123",
            "claim_attempt_index": 2,
            "claim_time_utc": "2026-05-06T12:00:00Z",
        },
    )
    write_json(run_dir / "RUN_META.json", {"source_sha": "abc123", "attempt_index": 2})
    write_json(run_dir / "RUN_STATUS.json", {"status": "complete", "sealed": True})
    write_json(
        run_dir / "timestamp_provenance.json",
        {
            "capture_window_opened_at": "2026-05-06T11:59:00Z",
            "claim_time_utc": "2026-05-06T12:00:00Z",
            "capture_window_closed_at": "2026-05-06T12:00:00Z",
            "raw_github_fetch_times": {
                "workflow_run": "2026-05-06T11:59:20Z",
                "pull_request": "2026-05-06T11:59:30Z",
                "commit": "2026-05-06T11:59:40Z",
            },
            "ordering_checks": {
                "claim_time_inside_capture_window": True,
                "all_raw_authority_fetched_by_claim_time": True,
            },
        },
    )
    verdict_dir = run_dir / "verdict"
    write_json(verdict_dir / "gate_request.json", {"claim": "claim.one"})
    write_json(verdict_dir / "gate_response.json", {"verdict": "PASS"})
    write_json(verdict_dir / "verdict_summary.json", {"verdict": "PASS"})
    write_json(verdict_dir / "scenario_result.json", {"accepted": True})
