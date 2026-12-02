# Engineering execution tracker

This tracker records work performed on the engineering sprint branch. Production
activation, paid providers, deployment, and merges remain disabled.

| ID | Status | Evidence |
| --- | --- | --- |
| T001 | complete | PR #46 inspected through commit `cf08ff3`; no CI checks or reviews were recorded at inspection time. |
| T002 | in progress | Reference-time validation and status allow-list under review. |
| T003 | in progress | In-memory, non-destructive deduplication is present; conflict reporting is being hardened. |
| T004-T008 | in progress | Existing PR #46 implementation audited; release gate remains fail-closed. |
| T009 | complete | Isolated prediction migration reviewed; downgrade is reverse-FK ordered and non-cascading. |
| T010 | pending | Requires fresh local checks and independent review. |
| T011-T017 | partial | Read-only local audit artifacts from PR #46 imported; provider/event verification remains pending. |
| T018 | complete | `scripts/export_occupancy.py` writes deterministic gzip CSV plus provenance manifest without database mutation. |
| T019-T030 | blocked | Synthetic archive/model runs require dependency and dataset validation. |
| T031-T037 | in progress | Versioned forecast contract imported and being aligned with the sprint response contract. |
| T038-T080 | pending | Downstream work stays separate from prediction stabilization. |

## Scope decisions

- Camera/CV and weather remain outside this sprint.
- Historical observations are never deleted; deduplication is in memory only.
- Synthetic evaluation cannot authorize production predictions.
- No provider requiring paid credentials is activated.

## Checkpoint 2026-12-02

Root issues found: the imported pipeline accepted a caller-supplied reference
time but did not pass it into validation, and its deduplication API did not
expose conflicting rows to audit reporting. Fixed on this branch. `uv run
pytest -q tests/prediction_service` passes 90 tests; Ruff and mypy pass for the
prediction scope. The repository-wide Hebrew scan still reports pre-existing
localized legal text and new GIS status literals, which requires a separate
encoding cleanup before the whole repository can meet the English-only rule.
