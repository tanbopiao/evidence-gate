# Changelog

## Unreleased

- Absorbed into [tanbopiao/evidence-gate](https://github.com/tanbopiao/evidence-gate) (2026-12-04, commit 3ccb90d): the audit-trail source is now maintained in this repository.
- Unified package entry point re-exports both the audit-trail checks and the ledger core (`EvidenceGate`).
- Regression suites merged (78 tests passing); CI workflow added.
- Original author attribution (Nick Cunningham, MIT) preserved with a provenance timeline in the README.


## 0.1.0

- Added completeness checks.
- Added timestamp ordering checks.
- Added raw-to-projected evidence helpers.
- Added scope bundle helpers.
- Added sample fixture, examples, and integration test.
