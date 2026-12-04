"""How to layer evidence-gate around an existing CI verdict."""

from pathlib import Path

from evidence_gate.completeness import check_completeness


def main() -> None:
    fixture_root = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
    run_dir = fixture_root / "sample_pass_run"

    existing_ci_verdict = "PASS"
    evidence_report = check_completeness(run_dir)
    acceptable_evidence_verdicts = {"complete", "complete_with_quarantine"}

    if (
        existing_ci_verdict == "PASS"
        and evidence_report.completeness_verdict not in acceptable_evidence_verdicts
    ):
        raise SystemExit("CI passed, but the audit trail is incomplete")

    print(
        {
            "ci_verdict": existing_ci_verdict,
            "evidence_verdict": evidence_report.completeness_verdict,
        }
    )


if __name__ == "__main__":
    main()
