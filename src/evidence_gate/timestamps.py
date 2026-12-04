"""Capture-window timestamp ordering checks.

The timestamp pattern records when raw authority was fetched and verifies those
fetches happened inside the declared capture window before the claim was made.
It reads caller-provided timestamps only; it never fetches CI state itself.
"""

from __future__ import annotations

from datetime import datetime, timezone

from evidence_gate.types import TimestampOrderingReport


def check_capture_window(
    raw_fetch_timestamps: dict[str, datetime],
    claim_time_utc: datetime,
    *,
    capture_window_opened_at: datetime,
    capture_window_closed_at: datetime,
) -> TimestampOrderingReport:
    """Check whether raw evidence fetches are admissible for a claim time."""

    missing_raw_fetches = not raw_fetch_timestamps
    claim_time_inside_capture_window = (
        capture_window_opened_at <= claim_time_utc <= capture_window_closed_at
    )
    out_of_window_fetches = [
        label
        for label, fetched_at in raw_fetch_timestamps.items()
        if not capture_window_opened_at <= fetched_at <= capture_window_closed_at
    ]
    late_fetches = [
        label
        for label, fetched_at in raw_fetch_timestamps.items()
        if fetched_at > claim_time_utc
    ]
    all_raw_authority_fetched_by_claim_time = (
        not missing_raw_fetches and not late_fetches
    )
    verdict = (
        "passing"
        if claim_time_inside_capture_window
        and all_raw_authority_fetched_by_claim_time
        and not out_of_window_fetches
        and not missing_raw_fetches
        else "failing"
    )

    return TimestampOrderingReport(
        claim_time_inside_capture_window=claim_time_inside_capture_window,
        all_raw_authority_fetched_by_claim_time=all_raw_authority_fetched_by_claim_time,
        out_of_window_fetches=out_of_window_fetches,
        late_fetches=late_fetches,
        verdict=verdict,
    )


def record_fetch(label: str, timestamps: dict[str, datetime]) -> None:
    """Record a UTC fetch timestamp under ``label`` in a caller-owned dict."""

    timestamps[label] = datetime.now(timezone.utc)
