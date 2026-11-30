# Feature 019: Tasks

**Status (2026-11-30)**: T001–T008 done (T008 approved by the team on 2026-11-30).

- [x] T001 Amend the constitution to 1.2.0 with the team's agreement (Sync Impact Report).
- [x] T002 Specify the feature (`spec.md`, `plan.md`, `contracts/hospital-pharmacy-api.md`).
- [x] T003 Backend: models, digest builder, store, local outbox provider, workflow, API, daily-update step (FR-001–FR-009).
- [x] T004 Backend tests `tests/integration/hospital-pharmacy/` (14 tests: matching and kinds, stored once, not-current sources, simulated addresses only, initials, step rules, delivery failure and retries, no clinical wording); scope guard.
- [x] T005 Frontend page, navigation and scope guard (FR-010); page tests with a fixture captured from the backend.
- [x] T006 Real data: digest for the example interests on releases 2026-10-06/2026-11-21 and the shortage file of 2026-11-21: 68 listed items, CURRENT, e-mail written (about 14 s the first time, for the catalogue load). Browser check at 320, 375, 768, 1024 and 1440 px: no overflow, no contrast failure; a step recorded through the page.
- [x] T007 Verify: backend 378 passed, frontend 134 passed; Ruff, Oxlint, Prettier and the TypeScript build clean.
- [x] T008 Obtain explicit approval before committing or pushing. *(Approved by the team on 2026-11-30.)*

## Convergence notes

- Every requirement FR-001–FR-010 has a test or a recorded manual check.
- Known limits: one pharmacy only; initials are not authenticated identities (as in 007); the e-mail is plain text; the first digest after a restart waits for the catalogue to load. "Same"/"Differs" compares the source text of strength and form, so differently written equal strengths show as "Differs".
