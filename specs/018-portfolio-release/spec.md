# Feature 018: Portfolio Release

**Status:** Approved specification (requested by Oli on 2026-11-21: roadmap direction A, last feature; team agreed)
**Branch:** feature/portfolio-release

## 1. Objective

Make the project understandable and demonstrable by someone who has not followed its development: a teacher, a reviewer, an employer or a pharmacist taking part in an interview.

## 2. Scope

### In scope
- `docs/architecture.md`: system context, data flow of a Basic Register release, the shortage and daily-update sequence, the review state machine, the hospital digest flow (Mermaid), a code map and the main design decisions.
- `docs/limitations-and-safety.md`: what the prototype does and does not do, data rules, known technical limits, what real use would need, and how the rules are enforced.
- `docs/demo-guide.md`: a 15-minute guided demo on simulated data, with talking points and fixes for common problems.
- `backend/tools/demo_data.py`: builds the demo database from the simulated fixtures through the application's own workflows.
- Screenshots of the demo in `docs/images/` (simulated data only).
- README links to these documents.

### Out of scope
- Interview findings: the interviews have not been held yet (roadmap §2.1); the README says so instead of inventing results.
- Hosting the demo online, video recording.

## 3. Requirements

- **FR-001** The demo data MUST come only from `tests/fixtures/` and `backend/seed/` and MUST be built by the application's workflows (no hand-written rows); it MUST NOT download anything.
- **FR-002** The tool MUST refuse to overwrite an existing folder unless `--force` is given, and print a summary (open cases, shortages, digest counts and status, deliveries).
- **FR-003** Every step of the demo guide MUST work on the built demo data as written.
- **FR-004** The documents MUST match the code: names of pages, buttons, endpoints, environment variables, test counts.
- **FR-005** The limitations statement MUST NOT claim validation or fitness for clinical or operational use.

## 4. Acceptance criteria

1. `python backend/tools/demo_data.py --out <folder>` gives 2 open cases, 2 shortages, a CURRENT digest with 2 changed items and one e-mail in the outbox; a second run without `--force` stops (integration test `tests/integration/demo-data/`).
2. The demo guide's steps 1–13 were followed in a browser on the demo data on 2026-11-21.
3. Mermaid diagrams render on GitHub.
4. All tests, lint and format pass.
