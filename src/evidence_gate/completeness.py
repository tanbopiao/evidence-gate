"""Completeness checks for CI evidence bundles.

The completeness pattern runs after a CI gate verdict and checks whether the
audit trail is structurally complete. It is intentionally separate from the gate
verdict: a build can be correct while its evidence bundle is incomplete.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from evidence_gate.scope import validate_scope_bundle
from evidence_gate.timestamps import check_capture_window
from evidence_gate.types import (
    ArtifactExpectation,
    CompletenessReport,
    ScopeBundle,
    TimestampOrderingReport,
)

DEFAULT_EXPECTATION = ArtifactExpectation(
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
    required_hash_files=(),
    lineage_projected_files=(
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
)


def check_completeness(
    run_dir: Path,
    *,
    expected_artifacts: ArtifactExpectation | None = None,
) -> CompletenessReport:
    """Check structural completeness for an already-captured CI evidence run."""

    run_dir = Path(run_dir)
    expectation = expected_artifacts or DEFAULT_EXPECTATION

    current_claim = _read_json(run_dir / "current_claim.json")
    run_meta = _read_json(run_dir / "RUN_META.json")
    run_status = _read_json(run_dir / "RUN_STATUS.json")
    timestamp_provenance = _read_json(run_dir / "timestamp_provenance.json")
    lineage_manifest = _read_json(run_dir / "lineage_manifest.json")

    run_meta_present = run_meta is not None
    run_status_present = run_status is not None
    claim_window_bounded, timestamp_provenance_self_consistent = (
        _check_timestamp_provenance(
            timestamp_provenance,
            expected_fetch_labels=_expected_fetch_labels(expectation.required_raw_files),
        )
    )
    current_claim_present = current_claim is not None
    claim_sha_present = _any_key_present(
        current_claim,
        keys=("claim_sha", "head_sha", "source_sha"),
    )
    claim_attempt_index_present = _any_key_present(
        current_claim,
        keys=("claim_attempt_index", "attempt_index", "run_attempt"),
    )
    raw_capture_complete = _all_files_present(run_dir, expectation.required_raw_files)
    projected_evidence_complete = _all_files_present(
        run_dir, expectation.required_projected_files
    )
    lineage_proven_for_all_projected_items = _lineage_proven(
        run_dir,
        lineage_manifest,
        _lineage_required_projected_files(run_dir, expectation),
    )
    source_sha_lineage_proven = _source_sha_lineage_proven(
        run_dir, current_claim, run_meta, lineage_manifest
    )
    scope_bundle_valid = _scope_bundle_valid(run_dir)
    verdict_artifacts_complete = _all_files_present(
        run_dir, expectation.required_verdict_files
    )
    required_hash_files_present = _all_files_present(
        run_dir, expectation.required_hash_files
    )
    lineage_paths_stay_in_run = _lineage_paths_stay_in_run(
        run_dir, lineage_manifest
    )
    quarantine_empty_or_explained = _quarantine_empty_or_explained(run_dir)

    checks = {
        "run_meta_present": run_meta_present,
        "run_status_present": run_status_present,
        "claim_window_bounded": claim_window_bounded,
        "timestamp_provenance_self_consistent": (
            timestamp_provenance_self_consistent
        ),
        "current_claim_present": current_claim_present,
        "claim_sha_present": claim_sha_present,
        "claim_attempt_index_present": claim_attempt_index_present,
        "raw_capture_complete": raw_capture_complete,
        "projected_evidence_complete": projected_evidence_complete,
        "lineage_proven_for_all_projected_items": (
            lineage_proven_for_all_projected_items
        ),
        "source_sha_lineage_proven": source_sha_lineage_proven,
        "scope_bundle_valid": scope_bundle_valid,
        "verdict_artifacts_complete": verdict_artifacts_complete,
        "required_hash_files_present": required_hash_files_present,
        "lineage_paths_stay_in_run": lineage_paths_stay_in_run,
        "quarantine_empty_or_explained": quarantine_empty_or_explained,
    }
    unsatisfied_conditions = [name for name, passed in checks.items() if not passed]

    completeness_verdict = "complete"
    status_value = _string_field(run_status, "status")
    if status_value.startswith("aborted"):
        completeness_verdict = "aborted"
    elif unsatisfied_conditions:
        completeness_verdict = "incomplete"
    elif _quarantine_has_entries(run_dir):
        completeness_verdict = "complete_with_quarantine"

    return CompletenessReport(
        run_meta_present=run_meta_present,
        run_status_present=run_status_present,
        claim_window_bounded=claim_window_bounded,
        timestamp_provenance_self_consistent=timestamp_provenance_self_consistent,
        current_claim_present=current_claim_present,
        claim_sha_present=claim_sha_present,
        claim_attempt_index_present=claim_attempt_index_present,
        raw_capture_complete=raw_capture_complete,
        projected_evidence_complete=projected_evidence_complete,
        lineage_proven_for_all_projected_items=lineage_proven_for_all_projected_items,
        source_sha_lineage_proven=source_sha_lineage_proven,
        scope_bundle_valid=scope_bundle_valid,
        verdict_artifacts_complete=verdict_artifacts_complete,
        required_hash_files_present=required_hash_files_present,
        lineage_paths_stay_in_run=lineage_paths_stay_in_run,
        quarantine_empty_or_explained=quarantine_empty_or_explained,
        completeness_verdict=completeness_verdict,
        unsatisfied_conditions=unsatisfied_conditions,
    )


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return None
    return payload if isinstance(payload, dict) else None


def _all_files_present(run_dir: Path, relative_paths: tuple[str, ...]) -> bool:
    return all((run_dir / relative_path).is_file() for relative_path in relative_paths)


def _lineage_required_projected_files(
    run_dir: Path,
    expectation: ArtifactExpectation,
) -> tuple[str, ...]:
    required = set(expectation.lineage_projected_files)
    required.update(expectation.required_projected_files)
    projected_dir = run_dir / "projected_evidence"
    if projected_dir.is_dir():
        required.update(
            path.relative_to(run_dir).as_posix()
            for path in projected_dir.rglob("*.json")
            if path.is_file()
        )
    return tuple(sorted(required))


def _check_timestamp_provenance(
    payload: dict[str, Any] | None,
    *,
    expected_fetch_labels: set[str],
) -> tuple[bool, bool]:
    if payload is None:
        return False, False
    ordering_checks = payload.get("ordering_checks")
    if not isinstance(ordering_checks, dict):
        return False, False

    recorded_claim_inside = bool(
        ordering_checks.get("claim_time_inside_capture_window")
    )
    recorded_raw_by_claim = bool(
        ordering_checks.get("all_raw_authority_fetched_by_claim_time")
    )
    recorded_bounded = recorded_claim_inside and recorded_raw_by_claim

    recomputed = _recompute_capture_window(
        payload,
        expected_fetch_labels=expected_fetch_labels,
    )
    if recomputed is None:
        return False, False

    recomputed_bounded = recomputed.verdict == "passing"
    recorded_bounded_matches_recomputed = recorded_bounded == recomputed_bounded
    self_consistent = (
        recorded_claim_inside == recomputed.claim_time_inside_capture_window
        and recorded_raw_by_claim == recomputed.all_raw_authority_fetched_by_claim_time
        and recorded_bounded_matches_recomputed
    )
    return recorded_bounded and recomputed_bounded, self_consistent


def _recompute_capture_window(
    payload: dict[str, Any],
    *,
    expected_fetch_labels: set[str],
) -> TimestampOrderingReport | None:
    claim_time = _parse_datetime(_string_field(payload, "claim_time_utc"))
    opened_at = _parse_datetime(_string_field(payload, "capture_window_opened_at"))
    closed_at = _parse_datetime(_string_field(payload, "capture_window_closed_at"))
    raw_fetch_payload = payload.get("raw_github_fetch_times")
    if (
        claim_time is None
        or opened_at is None
        or closed_at is None
        or not isinstance(raw_fetch_payload, dict)
    ):
        return None

    raw_fetch_timestamps = {
        label: fetched_at
        for label, value in raw_fetch_payload.items()
        if isinstance(label, str)
        if (fetched_at := _parse_datetime(value if isinstance(value, str) else ""))
        is not None
    }
    if len(raw_fetch_timestamps) != len(raw_fetch_payload):
        return None
    if not raw_fetch_timestamps:
        return None
    if not expected_fetch_labels.issubset(set(raw_fetch_timestamps)):
        return None

    return check_capture_window(
        raw_fetch_timestamps,
        claim_time,
        capture_window_opened_at=opened_at,
        capture_window_closed_at=closed_at,
    )


def _expected_fetch_labels(required_raw_files: tuple[str, ...]) -> set[str]:
    labels = set()
    for relative_path in required_raw_files:
        path = Path(relative_path)
        if len(path.parts) == 3 and path.parts[:2] == ("raw_evidence", "github"):
            labels.add(path.stem)
    return labels


def _parse_datetime(value: str) -> datetime | None:
    if not value:
        return None
    normalized = value.removesuffix("Z") + "+00:00" if value.endswith("Z") else value
    try:
        return datetime.fromisoformat(normalized)
    except ValueError:
        return None


def _any_key_present(
    *payloads: dict[str, Any] | None,
    keys: tuple[str, ...],
) -> bool:
    # Truthy semantics: a falsy value (empty string, 0, None) is treated as
    # absent. SHA strings and run_attempt indices are non-empty/non-zero by
    # construction, so this matches the intent of the named conditions.
    return any(
        isinstance(payload, dict) and any(payload.get(key) for key in keys)
        for payload in payloads
    )


def _lineage_entries(payload: dict[str, Any] | None) -> list[dict[str, Any]]:
    if payload is None:
        return []
    entries = payload.get("projection_lineage")
    if not isinstance(entries, list):
        return []
    return [entry for entry in entries if isinstance(entry, dict)]


def _lineage_proven(
    run_dir: Path,
    payload: dict[str, Any] | None,
    required_projected_files: tuple[str, ...],
) -> bool:
    entries = _lineage_entries(payload)
    if not entries:
        return False
    covered_projected_files = set()
    for entry in entries:
        projected_file = entry.get("projected_file")
        source_paths = entry.get("source_paths")
        if not isinstance(projected_file, str) or not isinstance(source_paths, list):
            return False
        if not source_paths:
            return False
        if not _path_exists(run_dir, projected_file):
            return False
        covered_projected_files.add(_relative_run_path(run_dir, projected_file))
        for source_path in source_paths:
            if not isinstance(source_path, str):
                return False
            if not _path_exists(run_dir, source_path):
                return False
    required = set(required_projected_files)
    if not required:
        return True
    return required.issubset(covered_projected_files)


def _source_sha_lineage_proven(
    run_dir: Path,
    current_claim: dict[str, Any] | None,
    run_meta: dict[str, Any] | None,
    lineage_manifest: dict[str, Any] | None,
) -> bool:
    lineage_sha = _string_field(lineage_manifest, "source_sha")
    if not lineage_sha:
        return False
    candidate_shas = {
        _string_field(current_claim, "claim_sha"),
        _string_field(current_claim, "head_sha"),
        _string_field(current_claim, "source_sha"),
        _string_field(run_meta, "source_sha"),
    }
    workflow_run = _read_json(run_dir / "raw_evidence/github/workflow_run.json")
    pull_request = _read_json(run_dir / "raw_evidence/github/pull_request.json")
    commit = _read_json(run_dir / "raw_evidence/github/commit.json")
    raw_shas = [
        _string_field(workflow_run, "head_sha"),
        _nested_string(pull_request, "head", "sha"),
        _string_field(commit, "sha"),
    ]
    raw_shas = [sha for sha in raw_shas if sha]
    if not raw_shas:
        return False
    return lineage_sha in candidate_shas and all(sha == lineage_sha for sha in raw_shas)


def _scope_bundle_valid(run_dir: Path) -> bool:
    owned_scope = _read_json(run_dir / "projected_evidence/owned_scope.json")
    boundary_limits = _read_json(run_dir / "projected_evidence/boundary_limits.json")
    honesty_credits = _read_json(run_dir / "projected_evidence/honesty_credits.json")
    if owned_scope is None or boundary_limits is None or honesty_credits is None:
        return False
    report = validate_scope_bundle(
        ScopeBundle(
            owned_scope=_string_list(owned_scope, "owned_scope"),
            boundary_limits=_string_list(boundary_limits, "boundary_limits"),
            honesty_credits=_string_list(honesty_credits, "honesty_credits"),
        )
    )
    return report.valid


def _lineage_paths_stay_in_run(run_dir: Path, payload: dict[str, Any] | None) -> bool:
    entries = _lineage_entries(payload)
    if not entries:
        return False
    paths: list[str] = []
    for entry in entries:
        projected_file = entry.get("projected_file")
        source_paths = entry.get("source_paths")
        if isinstance(projected_file, str):
            paths.append(projected_file)
        if isinstance(source_paths, list):
            paths.extend(path for path in source_paths if isinstance(path, str))
    return bool(paths) and all(_path_stays_in_run(run_dir, path) for path in paths)


def _quarantine_empty_or_explained(run_dir: Path) -> bool:
    if not run_dir.is_dir():
        return False
    quarantine_dir = run_dir / "quarantine"
    if not quarantine_dir.exists():
        return True
    entries = [entry for entry in quarantine_dir.iterdir() if entry.name != ".gitkeep"]
    if not entries:
        return True
    explanation_names = {"README.md", "EXPLANATION.md", "quarantine_explanation.json"}
    return any((quarantine_dir / name).is_file() for name in explanation_names)


def _quarantine_has_entries(run_dir: Path) -> bool:
    quarantine_dir = run_dir / "quarantine"
    if not quarantine_dir.exists():
        return False
    return any(entry.name != ".gitkeep" for entry in quarantine_dir.iterdir())


def _path_exists(run_dir: Path, path_value: str) -> bool:
    path = _coerce_run_path(run_dir, path_value)
    return path.is_file()


def _path_stays_in_run(run_dir: Path, path_value: str) -> bool:
    try:
        _coerce_run_path(run_dir, path_value).resolve().relative_to(run_dir.resolve())
    except (OSError, ValueError):
        return False
    return True


def _relative_run_path(run_dir: Path, path_value: str) -> str:
    path = _coerce_run_path(run_dir, path_value)
    try:
        return path.resolve().relative_to(run_dir.resolve()).as_posix()
    except (OSError, ValueError):
        return path.as_posix()


def _coerce_run_path(run_dir: Path, path_value: str) -> Path:
    path = Path(path_value)
    if path.is_absolute():
        return path
    return run_dir / path


def _string_field(payload: dict[str, Any] | None, key: str) -> str:
    if payload is None:
        return ""
    value = payload.get(key)
    return value if isinstance(value, str) else ""


def _nested_string(payload: dict[str, Any] | None, *keys: str) -> str:
    current: object = payload
    for key in keys:
        if not isinstance(current, dict):
            return ""
        current = current.get(key)
    return current if isinstance(current, str) else ""


def _string_list(payload: dict[str, Any], key: str) -> list[str]:
    value = payload.get(key)
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]
