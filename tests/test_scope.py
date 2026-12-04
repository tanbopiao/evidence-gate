from __future__ import annotations

import json
from pathlib import Path

from evidence_gate.scope import validate_scope_bundle, write_scope_bundle
from evidence_gate.types import ScopeBundle


def test_validate_scope_bundle_accepts_valid_scope() -> None:
    report = validate_scope_bundle(
        ScopeBundle(
            owned_scope=[
                "repo:public/example",
                "pull_request:42",
                "workflow_run:1001",
                "source_sha:abc123",
            ],
            boundary_limits=["does not claim deployment correctness"],
            honesty_credits=["limited to reviewed workflow run"],
        )
    )

    assert report.valid
    assert report.invalid_owned_scope_entries == []
    assert report.warnings == []


def test_validate_scope_bundle_rejects_empty_owned_scope() -> None:
    report = validate_scope_bundle(
        ScopeBundle(
            owned_scope=[],
            boundary_limits=["does not claim deployment correctness"],
            honesty_credits=[],
        )
    )

    assert not report.valid
    assert not report.owned_scope_present


def test_validate_scope_bundle_rejects_unknown_owned_scope_prefix() -> None:
    report = validate_scope_bundle(
        ScopeBundle(
            owned_scope=["environment:prod"],
            boundary_limits=["does not claim deployment correctness"],
            honesty_credits=[],
        )
    )

    assert not report.valid
    assert report.invalid_owned_scope_entries == ["environment:prod"]


def test_validate_scope_bundle_requires_boundary_limits() -> None:
    report = validate_scope_bundle(
        ScopeBundle(
            owned_scope=["repo:public/example"],
            boundary_limits=[],
            honesty_credits=[],
        )
    )

    assert not report.valid
    assert not report.boundary_limits_present


def test_validate_scope_bundle_warns_on_empty_honesty_credits() -> None:
    report = validate_scope_bundle(
        ScopeBundle(
            owned_scope=["repo:public/example"],
            boundary_limits=["does not claim deployment correctness"],
            honesty_credits=[],
        )
    )

    assert report.valid
    assert not report.honesty_credits_present
    assert report.warnings == ["honesty_credits_empty"]


def test_write_scope_bundle_writes_three_files(tmp_path: Path) -> None:
    write_scope_bundle(
        ScopeBundle(
            owned_scope=["repo:public/example"],
            boundary_limits=["does not claim deployment correctness"],
            honesty_credits=["limited to reviewed workflow run"],
        ),
        tmp_path,
    )

    assert json.loads((tmp_path / "owned_scope.json").read_text(encoding="utf-8")) == {
        "owned_scope": ["repo:public/example"]
    }
    assert json.loads(
        (tmp_path / "boundary_limits.json").read_text(encoding="utf-8")
    ) == {"boundary_limits": ["does not claim deployment correctness"]}
    assert json.loads(
        (tmp_path / "honesty_credits.json").read_text(encoding="utf-8")
    ) == {"honesty_credits": ["limited to reviewed workflow run"]}
