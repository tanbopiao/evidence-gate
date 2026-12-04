from __future__ import annotations

import shutil
from pathlib import Path

from evidence_gate.completeness import check_completeness
from evidence_gate.projection import project_github_run
from evidence_gate.scope import validate_scope_bundle, write_scope_bundle
from evidence_gate.timestamps import check_capture_window
from evidence_gate.types import ArtifactExpectation, ScopeBundle

FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "sample_pass_run"


def copy_fixture(tmp_path: Path) -> Path:
    run_dir = tmp_path / "run"
    shutil.copytree(FIXTURE_ROOT, run_dir)
    return run_dir


def test_all_patterns_integrate_on_sample_fixture(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    raw_dir = run_dir / "raw_evidence"
    projected_dir = run_dir / "projected_evidence"
    shutil.rmtree(projected_dir)
    (run_dir / "lineage_manifest.json").unlink()

    timestamp_report = check_capture_window(
        {
            "workflow_run": _parse_fixture_time("2026-05-06T11:59:20+00:00"),
            "pull_request": _parse_fixture_time("2026-05-06T11:59:30+00:00"),
            "commit": _parse_fixture_time("2026-05-06T11:59:40+00:00"),
        },
        _parse_fixture_time("2026-05-06T12:00:00+00:00"),
        capture_window_opened_at=_parse_fixture_time("2026-05-06T11:59:00+00:00"),
        capture_window_closed_at=_parse_fixture_time("2026-05-06T12:00:00+00:00"),
    )
    projection = project_github_run(
        raw_dir,
        projected_dir,
        declared_claims=["workflow.same_head_sha_preserved"],
    )
    scope_report = validate_scope_bundle(
        ScopeBundle(
            owned_scope=[
                "repo:public/example",
                "workflow_run:1001",
                "source_sha:abc123",
            ],
            boundary_limits=["does not claim deployment correctness"],
            honesty_credits=["limited to reviewed workflow run"],
        )
    )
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
        projected_dir,
    )
    completeness = check_completeness(
        run_dir,
        expected_artifacts=ArtifactExpectation(
            required_raw_files=(
                "raw_evidence/capture_manifest.json",
                "raw_evidence/github/workflow_run.json",
                "raw_evidence/github/pull_request.json",
                "raw_evidence/github/commit.json",
            ),
            required_projected_files=(
                "projected_evidence/projected_facts.json",
                "projected_evidence/supported_claims.json",
                "projected_evidence/anchor_refs.json",
                "projected_evidence/honesty_credits.json",
                "projected_evidence/owned_scope.json",
                "projected_evidence/boundary_limits.json",
                "projected_evidence/attempt_index.json",
                "projected_evidence/event_timestamps.json",
                "projected_evidence/projection_manifest.json",
            ),
            required_verdict_files=(
                "verdict/gate_request.json",
                "verdict/gate_response.json",
                "verdict/verdict_summary.json",
                "verdict/scenario_result.json",
            ),
            required_hash_files=(
                "hash_manifest.sha256",
                "raw_evidence/raw_hash_manifest.sha256",
                "projected_evidence/projection_hash_manifest.sha256",
                "verdict/verdict_hash_manifest.sha256",
            ),
        ),
    )

    assert timestamp_report.verdict == "passing"
    assert projection.projection_lineage
    assert scope_report.valid
    assert (projected_dir / "owned_scope.json").is_file()
    assert (projected_dir / "boundary_limits.json").is_file()
    assert (projected_dir / "honesty_credits.json").is_file()
    assert (run_dir / "lineage_manifest.json").is_file()
    assert completeness.completeness_verdict == "complete"


def test_integration_failure_mode_incomplete_bundle(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    (run_dir / "projected_evidence/anchor_refs.json").unlink()

    completeness = check_completeness(run_dir)

    assert completeness.completeness_verdict == "incomplete"
    assert "projected_evidence_complete" in completeness.unsatisfied_conditions


def _parse_fixture_time(value: str):
    from datetime import datetime

    return datetime.fromisoformat(value)
