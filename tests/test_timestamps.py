from datetime import datetime, timedelta, timezone

from evidence_gate.timestamps import check_capture_window, record_fetch


def test_record_fetch_adds_utc_timestamp() -> None:
    timestamps: dict[str, datetime] = {}

    record_fetch("workflow_run", timestamps)

    assert timestamps["workflow_run"].tzinfo is timezone.utc


def test_check_capture_window_passes_when_fetches_are_bounded() -> None:
    now = datetime.now(timezone.utc)
    report = check_capture_window(
        {
            "workflow_run": now - timedelta(seconds=20),
            "pull_request": now - timedelta(seconds=10),
        },
        now,
        capture_window_opened_at=now - timedelta(minutes=1),
        capture_window_closed_at=now,
    )

    assert report.verdict == "passing"
    assert report.claim_time_inside_capture_window
    assert report.all_raw_authority_fetched_by_claim_time
    assert report.out_of_window_fetches == []
    assert report.late_fetches == []


def test_check_capture_window_fails_late_fetches() -> None:
    now = datetime.now(timezone.utc)
    report = check_capture_window(
        {"workflow_run": now + timedelta(seconds=1)},
        now,
        capture_window_opened_at=now - timedelta(minutes=1),
        capture_window_closed_at=now + timedelta(minutes=1),
    )

    assert report.verdict == "failing"
    assert not report.all_raw_authority_fetched_by_claim_time
    assert report.late_fetches == ["workflow_run"]


def test_check_capture_window_fails_when_claim_outside_window() -> None:
    now = datetime.now(timezone.utc)
    report = check_capture_window(
        {"workflow_run": now - timedelta(minutes=2)},
        now,
        capture_window_opened_at=now - timedelta(minutes=3),
        capture_window_closed_at=now - timedelta(minutes=1),
    )

    assert report.verdict == "failing"
    assert not report.claim_time_inside_capture_window


def test_check_capture_window_fails_empty_fetch_dict() -> None:
    now = datetime.now(timezone.utc)
    report = check_capture_window(
        {},
        now,
        capture_window_opened_at=now - timedelta(minutes=1),
        capture_window_closed_at=now,
    )

    assert report.verdict == "failing"
    assert not report.all_raw_authority_fetched_by_claim_time
