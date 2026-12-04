"""Raw-to-projected evidence lineage helpers.

The projection pattern keeps immutable raw capture files separate from derived
gate-consumable facts. Every projected artifact should be accompanied by lineage
that names the raw files used to produce it.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

from evidence_gate.types import ProjectionLineageEntry, ProjectionResult


def project_github_run(
    raw_evidence_dir: Path,
    output_dir: Path,
    *,
    declared_claims: list[str],
) -> ProjectionResult:
    """Project GitHub Actions raw evidence into a derived evidence tree.

    ``raw_evidence_dir`` is expected to point at the run bundle's
    ``raw_evidence`` directory when callers want a root ``lineage_manifest.json``
    written for ``check_completeness``.

    Claim semantics remain caller-owned: this helper preserves
    ``declared_claims`` in projected artifacts, but it does not infer claim
    support from raw GitHub JSON.
    """

    raw_evidence_dir = Path(raw_evidence_dir)
    final_output_dir = Path(output_dir)
    output_dir = final_output_dir.with_name(f"{final_output_dir.name}.partial")
    if output_dir.exists():
        shutil.rmtree(output_dir)
    run_dir = (
        raw_evidence_dir.parent
        if raw_evidence_dir.name == "raw_evidence"
        else None
    )
    github_dir = raw_evidence_dir / "github"

    try:
        output_dir.mkdir(parents=True, exist_ok=True)

        workflow_run = _read_json(github_dir / "workflow_run.json")
        pull_request = _read_json(github_dir / "pull_request.json")
        commit = _read_json(github_dir / "commit.json")

        source_sha = _first_string(
            workflow_run.get("head_sha"),
            _nested_string(pull_request, "head", "sha"),
            commit.get("sha"),
        )
        workflow_run_id = workflow_run.get("id")
        pull_request_number = pull_request.get("number")
        claim_time_utc = _read_claim_time(raw_evidence_dir)

        supported_claims = {"supported_claims": list(declared_claims)}
        anchor_refs = {
            "anchor_refs": {
                claim: [
                    _format_path(github_dir / "workflow_run.json", run_dir),
                    _format_path(github_dir / "pull_request.json", run_dir),
                ]
                for claim in declared_claims
            }
        }
        projected_facts = {
            "bundle": {
                "decision_inputs": {
                    "claim_refs": list(declared_claims),
                    "declared_scope_limited": True,
                    "unsupported_claims": [],
                    "unresolved_claims": [],
                },
                "artifacts": [
                    {
                        "artifact_id": f"workflow-run-{workflow_run_id}",
                        "truth_status": "current",
                        "current_admitted": True,
                        "supports": list(declared_claims),
                        "source_sha": source_sha,
                        "workflow_run_id": workflow_run_id,
                    },
                    {
                        "artifact_id": f"pull-request-{pull_request_number}",
                        "truth_status": "current",
                        "current_admitted": True,
                        "supports": list(declared_claims),
                        "source_sha": source_sha,
                        "pull_request_number": pull_request_number,
                    },
                ],
            }
        }
        attempt_index = {
            "workflow_run_id": workflow_run_id,
            "claimed_attempt_index": workflow_run.get("run_attempt"),
            "observed_attempt_indices": [workflow_run.get("run_attempt")],
        }
        event_timestamps = {
            "event_timestamps": {
                "workflow_run_created_at": workflow_run.get("created_at"),
                "workflow_run_updated_at": workflow_run.get("updated_at"),
                "pull_request_created_at": pull_request.get("created_at"),
                "pull_request_updated_at": pull_request.get("updated_at"),
                "claim_time_utc": claim_time_utc,
            }
        }

        outputs = {
            "projected_facts.json": projected_facts,
            "supported_claims.json": supported_claims,
            "anchor_refs.json": anchor_refs,
            "attempt_index.json": attempt_index,
            "event_timestamps.json": event_timestamps,
        }
        projected_paths = tuple(final_output_dir / name for name in outputs)
        for name, payload in outputs.items():
            _write_json(output_dir / name, payload)

        lineage = tuple(
            ProjectionLineageEntry(
                projected_file=final_output_dir / name,
                source_paths=source_paths,
            )
            for name, source_paths in _projection_sources(github_dir).items()
        )
        manifest_path = final_output_dir / "projection_manifest.json"
        lineage_payload = [
            {
                "projected_file": _format_path(entry.projected_file, run_dir),
                "source_paths": [
                    _format_path(path, run_dir) for path in entry.source_paths
                ],
            }
            for entry in lineage
        ]
        _write_json(
            output_dir / "projection_manifest.json",
            {
                "source_sha": source_sha,
                "workflow_run_id": workflow_run_id,
                "claim_time_utc": claim_time_utc,
                "projected_files": [path.name for path in projected_paths],
                "projection_lineage": lineage_payload,
            },
        )
        hash_manifest_path = final_output_dir / "projection_hash_manifest.sha256"
        _write_sha256_manifest(
            output_dir,
            output_dir / "projection_hash_manifest.sha256",
        )

        if final_output_dir.exists():
            shutil.rmtree(final_output_dir)
        output_dir.rename(final_output_dir)
        _write_root_lineage_manifest(
            raw_evidence_dir,
            source_sha=source_sha,
            claim_time_utc=claim_time_utc,
            projection_lineage=lineage_payload,
        )
        return ProjectionResult(
            output_dir=final_output_dir,
            projected_files=projected_paths + (manifest_path, hash_manifest_path),
            projection_lineage=lineage,
        )
    except Exception:
        if output_dir.exists():
            shutil.rmtree(output_dir)
        raise


def _read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"expected JSON object at {path}")
    return payload


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _write_sha256_manifest(root_dir: Path, output_path: Path) -> None:
    lines = []
    for path in sorted(root_dir.rglob("*")):
        if not path.is_file() or path == output_path:
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        relative_path = path.relative_to(root_dir).as_posix()
        lines.append(f"{digest}  {relative_path}")
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _first_string(*values: object) -> str:
    for value in values:
        if isinstance(value, str) and value:
            return value
    return ""


def _nested_string(payload: dict[str, Any], *keys: str) -> str:
    current: object = payload
    for key in keys:
        if not isinstance(current, dict):
            return ""
        current = current.get(key)
    return current if isinstance(current, str) else ""


def _read_claim_time(raw_evidence_dir: Path) -> str:
    manifest_path = raw_evidence_dir / "capture_manifest.json"
    claim_time_utc = _first_string(_read_json(manifest_path).get("claim_time_utc"))
    if not claim_time_utc:
        raise ValueError(f"missing claim_time_utc in {manifest_path}")
    return claim_time_utc


def _write_root_lineage_manifest(
    raw_evidence_dir: Path,
    *,
    source_sha: str,
    claim_time_utc: str,
    projection_lineage: list[dict[str, object]],
) -> None:
    if raw_evidence_dir.name != "raw_evidence":
        return
    run_dir = raw_evidence_dir.parent
    _write_json(
        run_dir / "lineage_manifest.json",
        {
            "source_sha": source_sha,
            "claim_time_utc": claim_time_utc,
            "projection_lineage": projection_lineage,
        },
    )


def _projection_sources(github_dir: Path) -> dict[str, tuple[Path, ...]]:
    workflow_run = github_dir / "workflow_run.json"
    pull_request = github_dir / "pull_request.json"
    commit = github_dir / "commit.json"
    return {
        "projected_facts.json": (workflow_run, pull_request, commit),
        "supported_claims.json": (workflow_run, pull_request),
        "anchor_refs.json": (workflow_run, pull_request),
        "attempt_index.json": (workflow_run,),
        "event_timestamps.json": (workflow_run, pull_request),
        "projection_manifest.json": (workflow_run, pull_request, commit),
    }


def _format_path(path: Path, run_dir: Path | None) -> str:
    if run_dir is None:
        return str(path)
    try:
        return path.resolve().relative_to(run_dir.resolve()).as_posix()
    except (OSError, ValueError):
        return str(path)
