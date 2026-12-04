"""Owned-scope, boundary-limits, and honesty-credit helpers.

The scope pattern requires a run to state what it owns, what it does not claim,
and what limitations deserve explicit credit. This keeps an evidence bundle from
quietly expanding beyond the facts it actually captured.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from evidence_gate.types import ScopeBundle, ScopeValidationReport

OWNED_SCOPE_PREFIXES = (
    "repo:",
    "pull_request:",
    "branch:",
    "workflow_run:",
    "source_sha:",
)


def validate_scope_bundle(bundle: ScopeBundle) -> ScopeValidationReport:
    """Validate the explicit scope triple for a CI evidence run."""

    invalid_owned_scope_entries = [
        entry
        for entry in bundle.owned_scope
        if not isinstance(entry, str) or not entry.startswith(OWNED_SCOPE_PREFIXES)
    ]
    owned_scope_present = bool(bundle.owned_scope) and not invalid_owned_scope_entries
    boundary_limits_present = bool(bundle.boundary_limits)
    honesty_credits_present = bool(bundle.honesty_credits)
    warnings = []
    if not honesty_credits_present:
        warnings.append("honesty_credits_empty")

    valid = owned_scope_present and boundary_limits_present
    return ScopeValidationReport(
        owned_scope_present=owned_scope_present,
        boundary_limits_present=boundary_limits_present,
        honesty_credits_present=honesty_credits_present,
        invalid_owned_scope_entries=invalid_owned_scope_entries,
        warnings=warnings,
        valid=valid,
    )


def write_scope_bundle(bundle: ScopeBundle, output_dir: Path) -> None:
    """Write owned scope, boundary limits, and honesty credits to ``output_dir``."""

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / "owned_scope.json", {"owned_scope": bundle.owned_scope})
    _write_json(
        output_dir / "boundary_limits.json",
        {"boundary_limits": bundle.boundary_limits},
    )
    _write_json(
        output_dir / "honesty_credits.json",
        {"honesty_credits": bundle.honesty_credits},
    )
    _append_scope_lineage(output_dir)


def _write_json(path: Path, payload: dict[str, list[str]]) -> None:
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _append_scope_lineage(output_dir: Path) -> None:
    if output_dir.name != "projected_evidence":
        return
    run_dir = output_dir.parent
    lineage_path = run_dir / "lineage_manifest.json"
    if not lineage_path.is_file():
        return
    try:
        payload = json.loads(lineage_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return
    if not isinstance(payload, dict):
        return
    entries = payload.get("projection_lineage")
    if not isinstance(entries, list):
        return

    source_paths = (
        ["current_claim.json"] if (run_dir / "current_claim.json").is_file() else []
    )
    for name in ("owned_scope.json", "boundary_limits.json", "honesty_credits.json"):
        _upsert_lineage_entry(
            entries,
            {
                "projected_file": f"projected_evidence/{name}",
                "source_paths": source_paths,
            },
        )
    lineage_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _upsert_lineage_entry(
    entries: list[Any],
    new_entry: dict[str, object],
) -> None:
    projected_file = new_entry["projected_file"]
    for index, entry in enumerate(entries):
        if isinstance(entry, dict) and entry.get("projected_file") == projected_file:
            entries[index] = new_entry
            return
    entries.append(new_entry)
