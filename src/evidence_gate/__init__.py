"""Deterministic CI audit-trail checks for GitHub Actions evidence bundles.

This package ships two layers:

- The audit-trail checks (completeness / projection / scope / timestamps),
  published to PyPI as ``evidence-gate``.
- The MCP evidence-gate ledger core (:mod:`evidence_gate.ledger`), re-exported
  below so existing MCP-server and CLI entry points keep working unchanged.
"""

from evidence_gate.completeness import check_completeness
from evidence_gate.ledger import (
    Anchor,
    AnchorLedger,
    DuplicateEvidenceError,
    EmptyPayloadError,
    Evidence,
    EvidenceGate,
    EvidenceGateError,
    VerificationReport,
    canonical,
    demo,
)
from evidence_gate.projection import project_github_run
from evidence_gate.scope import validate_scope_bundle, write_scope_bundle
from evidence_gate.timestamps import check_capture_window, record_fetch

__all__ = [
    "Anchor",
    "AnchorLedger",
    "DuplicateEvidenceError",
    "EmptyPayloadError",
    "Evidence",
    "EvidenceGate",
    "EvidenceGateError",
    "VerificationReport",
    "canonical",
    "check_capture_window",
    "check_completeness",
    "demo",
    "project_github_run",
    "record_fetch",
    "validate_scope_bundle",
    "write_scope_bundle",
]
