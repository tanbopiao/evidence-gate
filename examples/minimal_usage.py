"""Minimal evidence-gate usage."""

from pathlib import Path

from evidence_gate.completeness import check_completeness


def main() -> None:
    fixture_root = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
    report = check_completeness(fixture_root / "sample_pass_run")
    print(report.completeness_verdict)
    print(report.unsatisfied_conditions)


if __name__ == "__main__":
    main()
