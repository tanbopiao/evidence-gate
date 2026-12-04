from __future__ import annotations

import json
import shutil
from pathlib import Path

from evidence_gate.completeness import check_completeness
from evidence_gate.types import ArtifactExpectation

FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "sample_pass_run"


def copy_fixture(tmp_path: Path) -> Path:
    run_dir = tmp_path / "run"
    shutil.copytree(FIXTURE_ROOT, run_dir)
    return run_dir


def load_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: dict[str, object]) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def test_complete_fixture_returns_complete(tmp_path: Path) -> None:
    report = check_completeness(copy_fixture(tmp_path))

    assert report.completeness_verdict == "complete"
    assert report.unsatisfied_conditions == []
    assert report.claim_window_bounded
    assert report.raw_capture_complete
    assert report.projected_evidence_complete
    assert report.lineage_proven_for_all_projected_items


def test_missing_current_claim_is_named(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    (run_dir / "current_claim.json").unlink()

    report = check_completeness(run_dir)

    assert report.completeness_verdict == "incomplete"
    assert "current_claim_present" in report.unsatisfied_conditions


def test_missing_run_meta_is_named(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    (run_dir / "RUN_META.json").unlink()

    report = check_completeness(run_dir)

    assert report.completeness_verdict == "incomplete"
    assert not report.run_meta_present
    assert "run_meta_present" in report.unsatisfied_conditions


def test_missing_run_status_is_named(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    (run_dir / "RUN_STATUS.json").unlink()

    report = check_completeness(run_dir)

    assert report.completeness_verdict == "incomplete"
    assert not report.run_status_present
    assert "run_status_present" in report.unsatisfied_conditions


def test_missing_claim_sha_is_named(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    current_claim_path = run_dir / "current_claim.json"
    run_meta_path = run_dir / "RUN_META.json"
    current_claim = load_json(current_claim_path)
    run_meta = load_json(run_meta_path)
    current_claim.pop("claim_sha")
    run_meta.pop("source_sha")
    write_json(current_claim_path, current_claim)
    write_json(run_meta_path, run_meta)

    report = check_completeness(run_dir)

    assert not report.claim_sha_present
    assert "claim_sha_present" in report.unsatisfied_conditions


def test_claim_sha_requires_current_claim_even_if_run_meta_has_sha(
    tmp_path: Path,
) -> None:
    run_dir = copy_fixture(tmp_path)
    current_claim_path = run_dir / "current_claim.json"
    current_claim = load_json(current_claim_path)
    current_claim.pop("claim_sha")
    write_json(current_claim_path, current_claim)

    report = check_completeness(run_dir)

    assert not report.claim_sha_present
    assert "claim_sha_present" in report.unsatisfied_conditions


def test_claim_sha_can_exist_without_run_meta_sha(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    run_meta_path = run_dir / "RUN_META.json"
    run_meta = load_json(run_meta_path)
    run_meta.pop("source_sha")
    write_json(run_meta_path, run_meta)

    report = check_completeness(run_dir)

    assert report.claim_sha_present
    assert "claim_sha_present" not in report.unsatisfied_conditions


def test_missing_claim_attempt_index_is_named(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    current_claim_path = run_dir / "current_claim.json"
    run_meta_path = run_dir / "RUN_META.json"
    current_claim = load_json(current_claim_path)
    run_meta = load_json(run_meta_path)
    current_claim.pop("claim_attempt_index")
    run_meta.pop("attempt_index")
    write_json(current_claim_path, current_claim)
    write_json(run_meta_path, run_meta)

    report = check_completeness(run_dir)

    assert not report.claim_attempt_index_present
    assert "claim_attempt_index_present" in report.unsatisfied_conditions


def test_claim_attempt_index_requires_current_claim_even_if_run_meta_has_attempt(
    tmp_path: Path,
) -> None:
    run_dir = copy_fixture(tmp_path)
    current_claim_path = run_dir / "current_claim.json"
    current_claim = load_json(current_claim_path)
    current_claim.pop("claim_attempt_index")
    write_json(current_claim_path, current_claim)

    report = check_completeness(run_dir)

    assert not report.claim_attempt_index_present
    assert "claim_attempt_index_present" in report.unsatisfied_conditions


def test_claim_attempt_index_can_exist_without_run_meta_attempt(
    tmp_path: Path,
) -> None:
    run_dir = copy_fixture(tmp_path)
    run_meta_path = run_dir / "RUN_META.json"
    run_meta = load_json(run_meta_path)
    run_meta.pop("attempt_index")
    write_json(run_meta_path, run_meta)

    report = check_completeness(run_dir)

    assert report.claim_attempt_index_present
    assert "claim_attempt_index_present" not in report.unsatisfied_conditions


def test_late_raw_fetch_breaks_claim_window(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    timestamps_path = run_dir / "timestamp_provenance.json"
    payload = load_json(timestamps_path)
    ordering = payload["ordering_checks"]
    assert isinstance(ordering, dict)
    ordering["all_raw_authority_fetched_by_claim_time"] = False
    write_json(timestamps_path, payload)

    report = check_completeness(run_dir)

    assert not report.claim_window_bounded
    assert "claim_window_bounded" in report.unsatisfied_conditions


def test_timestamp_booleans_are_recomputed_not_trusted(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    timestamps_path = run_dir / "timestamp_provenance.json"
    payload = load_json(timestamps_path)
    raw_fetches = payload["raw_github_fetch_times"]
    assert isinstance(raw_fetches, dict)
    raw_fetches["workflow_run"] = "2026-05-06T12:00:01Z"
    write_json(timestamps_path, payload)

    report = check_completeness(run_dir)

    assert not report.claim_window_bounded
    assert not report.timestamp_provenance_self_consistent
    assert "claim_window_bounded" in report.unsatisfied_conditions
    assert "timestamp_provenance_self_consistent" in report.unsatisfied_conditions


def test_out_of_window_fetch_breaks_claim_window(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    timestamps_path = run_dir / "timestamp_provenance.json"
    payload = load_json(timestamps_path)
    raw_fetches = payload["raw_github_fetch_times"]
    assert isinstance(raw_fetches, dict)
    raw_fetches["workflow_run"] = "2026-05-06T11:58:59Z"
    write_json(timestamps_path, payload)

    report = check_completeness(run_dir)

    assert not report.claim_window_bounded
    assert not report.timestamp_provenance_self_consistent
    assert "claim_window_bounded" in report.unsatisfied_conditions
    assert "timestamp_provenance_self_consistent" in report.unsatisfied_conditions


def test_timestamp_booleans_must_match_recomputed_truth(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    timestamps_path = run_dir / "timestamp_provenance.json"
    payload = load_json(timestamps_path)
    ordering = payload["ordering_checks"]
    assert isinstance(ordering, dict)
    ordering["all_raw_authority_fetched_by_claim_time"] = False
    write_json(timestamps_path, payload)

    report = check_completeness(run_dir)

    assert not report.claim_window_bounded
    assert not report.timestamp_provenance_self_consistent
    assert "timestamp_provenance_self_consistent" in report.unsatisfied_conditions


def test_timestamp_recompute_failure_fails_closed(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    timestamps_path = run_dir / "timestamp_provenance.json"
    payload = load_json(timestamps_path)
    payload.pop("raw_github_fetch_times")
    write_json(timestamps_path, payload)

    report = check_completeness(run_dir)

    assert not report.claim_window_bounded
    assert not report.timestamp_provenance_self_consistent
    assert "claim_window_bounded" in report.unsatisfied_conditions
    assert "timestamp_provenance_self_consistent" in report.unsatisfied_conditions


def test_missing_required_raw_fetch_timestamp_fails_closed(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    timestamps_path = run_dir / "timestamp_provenance.json"
    payload = load_json(timestamps_path)
    raw_fetches = payload["raw_github_fetch_times"]
    assert isinstance(raw_fetches, dict)
    raw_fetches.pop("commit")
    write_json(timestamps_path, payload)

    report = check_completeness(run_dir)

    assert not report.claim_window_bounded
    assert not report.timestamp_provenance_self_consistent
    assert "claim_window_bounded" in report.unsatisfied_conditions
    assert "timestamp_provenance_self_consistent" in report.unsatisfied_conditions


def test_missing_raw_file_breaks_raw_capture(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    (run_dir / "raw_evidence/github/workflow_run.json").unlink()

    report = check_completeness(run_dir)

    assert not report.raw_capture_complete
    assert "raw_capture_complete" in report.unsatisfied_conditions
    assert "lineage_proven_for_all_projected_items" in report.unsatisfied_conditions


def test_missing_projected_file_breaks_projected_evidence(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    (run_dir / "projected_evidence/projected_facts.json").unlink()

    report = check_completeness(run_dir)

    assert not report.projected_evidence_complete
    assert "projected_evidence_complete" in report.unsatisfied_conditions
    assert "lineage_proven_for_all_projected_items" in report.unsatisfied_conditions


def test_missing_lineage_entry_breaks_lineage_coverage(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    lineage_path = run_dir / "lineage_manifest.json"
    payload = load_json(lineage_path)
    entries = payload["projection_lineage"]
    assert isinstance(entries, list)
    payload["projection_lineage"] = [
        entry
        for entry in entries
        if not (
            isinstance(entry, dict)
            and str(entry.get("projected_file", "")).endswith("attempt_index.json")
        )
    ]
    write_json(lineage_path, payload)

    report = check_completeness(run_dir)

    assert not report.lineage_proven_for_all_projected_items
    assert "lineage_proven_for_all_projected_items" in report.unsatisfied_conditions


def test_scope_projected_file_without_lineage_breaks_coverage(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    lineage_path = run_dir / "lineage_manifest.json"
    payload = load_json(lineage_path)
    entries = payload["projection_lineage"]
    assert isinstance(entries, list)
    payload["projection_lineage"] = [
        entry
        for entry in entries
        if not (
            isinstance(entry, dict)
            and str(entry.get("projected_file", "")).endswith("boundary_limits.json")
        )
    ]
    write_json(lineage_path, payload)

    report = check_completeness(run_dir)

    assert not report.lineage_proven_for_all_projected_items
    assert "lineage_proven_for_all_projected_items" in report.unsatisfied_conditions


def test_extra_projected_json_without_lineage_breaks_coverage(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    write_json(run_dir / "projected_evidence/extra_projected.json", {"extra": True})

    report = check_completeness(run_dir)

    assert not report.lineage_proven_for_all_projected_items
    assert "lineage_proven_for_all_projected_items" in report.unsatisfied_conditions


def test_empty_lineage_source_paths_breaks_coverage(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    lineage_path = run_dir / "lineage_manifest.json"
    payload = load_json(lineage_path)
    entries = payload["projection_lineage"]
    assert isinstance(entries, list)
    first_entry = entries[0]
    assert isinstance(first_entry, dict)
    first_entry["source_paths"] = []
    write_json(lineage_path, payload)

    report = check_completeness(run_dir)

    assert not report.lineage_proven_for_all_projected_items
    assert "lineage_proven_for_all_projected_items" in report.unsatisfied_conditions


def test_source_sha_mismatch_breaks_lineage(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    lineage_path = run_dir / "lineage_manifest.json"
    payload = load_json(lineage_path)
    payload["source_sha"] = "different"
    write_json(lineage_path, payload)

    report = check_completeness(run_dir)

    assert not report.source_sha_lineage_proven
    assert "source_sha_lineage_proven" in report.unsatisfied_conditions


def test_raw_workflow_sha_mismatch_breaks_lineage(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    workflow_path = run_dir / "raw_evidence/github/workflow_run.json"
    payload = load_json(workflow_path)
    payload["head_sha"] = "different"
    write_json(workflow_path, payload)

    report = check_completeness(run_dir)

    assert not report.source_sha_lineage_proven
    assert "source_sha_lineage_proven" in report.unsatisfied_conditions


def test_empty_owned_scope_breaks_scope_bundle_valid(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    write_json(run_dir / "projected_evidence/owned_scope.json", {"owned_scope": []})

    report = check_completeness(run_dir)

    assert not report.scope_bundle_valid
    assert "scope_bundle_valid" in report.unsatisfied_conditions
    assert report.completeness_verdict == "incomplete"


def test_missing_verdict_artifact_is_named(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    (run_dir / "verdict/verdict_summary.json").unlink()

    report = check_completeness(run_dir)

    assert not report.verdict_artifacts_complete
    assert "verdict_artifacts_complete" in report.unsatisfied_conditions


def test_hash_manifests_are_optional_by_default(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    (run_dir / "hash_manifest.sha256").unlink()
    (run_dir / "raw_evidence/raw_hash_manifest.sha256").unlink()
    (run_dir / "verdict/verdict_hash_manifest.sha256").unlink()

    report = check_completeness(run_dir)

    assert report.required_hash_files_present
    assert "required_hash_files_present" not in report.unsatisfied_conditions


def test_custom_expectation_can_require_hash_manifests(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    (run_dir / "hash_manifest.sha256").unlink()

    report = check_completeness(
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
            required_hash_files=("hash_manifest.sha256",),
            lineage_projected_files=(
                "projected_evidence/projected_facts.json",
                "projected_evidence/supported_claims.json",
                "projected_evidence/anchor_refs.json",
                "projected_evidence/attempt_index.json",
                "projected_evidence/event_timestamps.json",
            ),
        ),
    )

    assert not report.required_hash_files_present
    assert "required_hash_files_present" in report.unsatisfied_conditions


def test_lineage_outside_run_breaks_mutable_state_check(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    lineage_path = run_dir / "lineage_manifest.json"
    payload = load_json(lineage_path)
    entries = payload["projection_lineage"]
    assert isinstance(entries, list)
    first_entry = entries[0]
    assert isinstance(first_entry, dict)
    first_entry["source_paths"] = ["/tmp/foreign/workflow_run.json"]
    write_json(lineage_path, payload)

    report = check_completeness(run_dir)

    assert not report.lineage_paths_stay_in_run
    assert "lineage_paths_stay_in_run" in report.unsatisfied_conditions


def test_unexplained_quarantine_breaks_quarantine_check(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    (run_dir / "quarantine/foreign.json").write_text("{}\n", encoding="utf-8")

    report = check_completeness(run_dir)

    assert not report.quarantine_empty_or_explained
    assert "quarantine_empty_or_explained" in report.unsatisfied_conditions


def test_missing_run_dir_fails_quarantine_check(tmp_path: Path) -> None:
    report = check_completeness(tmp_path / "missing-run")

    assert not report.quarantine_empty_or_explained
    assert "quarantine_empty_or_explained" in report.unsatisfied_conditions


def test_explained_quarantine_returns_complete_with_quarantine(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    (run_dir / "quarantine/foreign.json").write_text("{}\n", encoding="utf-8")
    (run_dir / "quarantine/EXPLANATION.md").write_text(
        "Foreign artifact preserved for context.\n",
        encoding="utf-8",
    )

    report = check_completeness(run_dir)

    assert report.quarantine_empty_or_explained
    assert report.completeness_verdict == "complete_with_quarantine"
    assert report.unsatisfied_conditions == []


def test_aborted_status_returns_aborted(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    status_path = run_dir / "RUN_STATUS.json"
    payload = load_json(status_path)
    payload["status"] = "aborted_incomplete"
    write_json(status_path, payload)

    report = check_completeness(run_dir)

    assert report.completeness_verdict == "aborted"


def test_custom_expectation_can_narrow_required_files(tmp_path: Path) -> None:
    run_dir = copy_fixture(tmp_path)
    (run_dir / "raw_evidence/github/commit.json").unlink()

    report = check_completeness(
        run_dir,
        expected_artifacts=ArtifactExpectation(
            required_raw_files=(
                "raw_evidence/capture_manifest.json",
                "raw_evidence/github/workflow_run.json",
                "raw_evidence/github/pull_request.json",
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
            lineage_projected_files=(
                "projected_evidence/projected_facts.json",
                "projected_evidence/supported_claims.json",
                "projected_evidence/anchor_refs.json",
                "projected_evidence/attempt_index.json",
                "projected_evidence/event_timestamps.json",
            ),
        ),
    )

    assert report.raw_capture_complete
