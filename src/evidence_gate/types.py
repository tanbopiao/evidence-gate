"""Shared result types for evidence-gate.

The package uses stdlib dataclasses for v0.1.0 so the core library remains
dependency-free. These types describe audit-trail structure; they do not execute
CI jobs, fetch network state, or decide whether the underlying CI verdict is
correct.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

CompletenessVerdict = Literal[
    "complete",
    "complete_with_quarantine",
    "incomplete",
    "aborted",
]
TimestampVerdict = Literal["passing", "failing"]


@dataclass(frozen=True)
class ArtifactExpectation:
    """Expected structural artifacts for a CI evidence bundle."""

    required_raw_files: tuple[str, ...] = ()
    required_projected_files: tuple[str, ...] = ()
    required_verdict_files: tuple[str, ...] = ()
    required_hash_files: tuple[str, ...] = ()
    lineage_projected_files: tuple[str, ...] = ()


@dataclass(frozen=True)
class CompletenessReport:
    """Meta-verdict over the structural integrity of an evidence bundle."""

    run_meta_present: bool
    run_status_present: bool
    claim_window_bounded: bool
    timestamp_provenance_self_consistent: bool
    current_claim_present: bool
    claim_sha_present: bool
    claim_attempt_index_present: bool
    raw_capture_complete: bool
    projected_evidence_complete: bool
    lineage_proven_for_all_projected_items: bool
    source_sha_lineage_proven: bool
    scope_bundle_valid: bool
    verdict_artifacts_complete: bool
    required_hash_files_present: bool
    lineage_paths_stay_in_run: bool
    quarantine_empty_or_explained: bool
    completeness_verdict: CompletenessVerdict
    unsatisfied_conditions: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class TimestampOrderingReport:
    """Verdict over capture-window timestamp ordering."""

    claim_time_inside_capture_window: bool
    all_raw_authority_fetched_by_claim_time: bool
    out_of_window_fetches: list[str]
    late_fetches: list[str]
    verdict: TimestampVerdict


@dataclass(frozen=True)
class ProjectionLineageEntry:
    """One projected artifact and the raw files used to derive it."""

    projected_file: Path
    source_paths: tuple[Path, ...]


@dataclass(frozen=True)
class ProjectionResult:
    """Result returned after writing projected evidence."""

    output_dir: Path
    projected_files: tuple[Path, ...]
    projection_lineage: tuple[ProjectionLineageEntry, ...]


@dataclass(frozen=True)
class ScopeBundle:
    """The explicit scope triple for a CI evidence run."""

    owned_scope: list[str]
    boundary_limits: list[str]
    honesty_credits: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ScopeValidationReport:
    """Validation result for owned scope, boundary limits, and honesty credits."""

    owned_scope_present: bool
    boundary_limits_present: bool
    honesty_credits_present: bool
    invalid_owned_scope_entries: list[str]
    warnings: list[str]
    valid: bool
