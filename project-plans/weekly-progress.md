# Weekly Progress

Team: Alison, Cassiy, Oli

Entries from week 42 onward were written on 2026-11-21 from the git history (commit dates and authors). The team should check them and add anything that is not in the commits, such as meetings and decisions made outside the repository.

## Week 41 (2026-10-05 – 2026-10-11)

Date: 2026-10-07

### Completed This Week

- The team created the GitHub repository and agreed to use feature branches and Pull Requests.
- Oli created the repository, Constitution v1.1.0, the first Specification and the implementation Plan for `001-ingestion-case-pipeline`.
- Cassiy created `feature/cassiy` with an initial use case, data model and synthetic patient and medication data.
- Alison created `feature/alison` and documented the team progress and workflow.

### Current Status

- `main` contains the course template, Constitution v1.1.0, and the first feature Specification and Plan.
- Cassiy's data-model branch has not been merged yet.
- No GitHub Issues or Pull Requests have been created yet.
- No `tasks.md`, application code, n8n workflow, API or automated tests exist yet.

### Next Steps

1. Review Cassiy's branch and connect it with the first feature specification.
2. Create implementation tasks with `/speckit-tasks`.
3. Create GitHub Issues for the agreed tasks.
4. Implement and test the first small feature slice.
5. Add evidence and update the project documentation.

## Week 42 (2026-10-12 – 2026-10-18)

- **Cassiy** (13 Oct): merged `main` into `feature/cassiy` and removed the preliminary files that the main implementation replaced. Implemented T011–T015 of feature 001: review-case creation tests, case-list contract tests, review-case domain types, ordered snapshot comparison, and exact matching with NEW case creation.
- **Alison** (14 Oct): implemented T016–T020: the read operation for open cases, the first open-case list and evidence view, the end-to-end slice from fixture to review page, and the first parser and ingestion contract tests.
- The weekly-progress "next steps" 1, 2 and 4 were done: Cassiy's work was connected to the specification, `tasks.md` existed, and the first slice was implemented and tested.

## Week 43 (2026-10-19 – 2026-10-25)

- No commits this week.

## Week 44 (2026-10-26 – 2026-11-01)

- **Alison** (28 Oct): implemented T021–T022, normalisation of the Fimea XML with integration tests; merged her T016–T020 and documentation work into `main`; updated the meeting memo template.
- **Cassiy** (28 Oct): implemented T023–T024, capture and validation of source releases; merged `feature/cassiy` (31 Oct).

## Week 45 (2026-11-02 – 2026-11-08)

- **Oli** (3 Nov): implemented T025, the scheduled n8n workflow that downloads Fimea's Basic Register and sends it to the backend.
- **Oli** (4 Nov): clarified the constitution's completion and convergence requirements; updated and reorganised the README and documentation.
- **Oli** (8 Nov): completed T026, the path from release ingestion to review cases (Pull Request #26).

## Week 46 (2026-11-09 – 2026-11-15)

- **Cassiy**: T027 matching unit tests (10 Nov) and T029 explicit matching outcomes (13 Nov).
- **Alison**: T028 integration test for repeated ingestion evidence (10 Nov) and T030 review-case uniqueness when a release is processed again (13 Nov).

## Week 47 (2026-11-16 – 2026-11-22)

Status on 2026-11-21.

### Completed This Week

- **Feature 001 finished** (18 Nov, Oli): integrated T027–T030 (Pull Requests #27 and #30); one case per package update and for packages no longer in the register; active substances paired by substance code instead of list position; unavailable evidence reported and identical downloads stored once; Fimea CC BY 4.0 licence and attribution; T031–T036: unmatched and ambiguous outcomes, quickstart with real results, guards that all test data is simulated and that the app makes no clinical decisions, and spec documents aligned with the code.
- **Features 002, 003 and 004** (20 Nov, Oli; Pull Requests #33–#38): easier-to-read case review, the application shell with About the Data and case search, and the interactive Medicine Catalogue, tested with a real Fimea release.
- **Features 005 and 006** (21 Nov, Oli): "Check for new Fimea release" on About the Data; the Medicine Shortages page with Fimea's shortage file and a daily automatic update. Both passed convergence reviews and were approved.
- **Validation** (21 Nov): two real Fimea releases (2026-10-06 and 2026-11-21) were compared. Change detection was correct (1,915 changed and 21 removed packages); 44 % of the changes were Fimea's own data clean-ups, and VNR changes were not detected. Report: `docs/validation/2026-11-21-real-release-comparison.md`.
- **Feature 007** (21 Nov): pharmacists can record a review on a case (in progress, two reviewed outcomes, reopen) with initials and a note; changes in shortage data create review cases. Approved.
- **Decisions** (21 Nov): T016, the backend's daily update is the only scheduler and the n8n workflow is switched off; T018, a VNR change now counts as a change.
- **Feature 008** (21 Nov): labels for likely source clean-ups ("Spacing or letter case only", "Active-substance fields only") and an optional switch to set them aside. Approved after checking it on the real-data demo.
- **Features 009–016** (21 Nov, evening): a faster, lighter catalogue (a real release now reads in about 12 s and 400 MB instead of 33 s and 2.3 GB); Source History with automatic quality checks of each new release; CSV exports of cases and review history; marks for what is new since the last visit; each package's change history in the catalogue; field-completeness and source-structure checks; linked records for each package and product (direction A, first feature); and supply signals, shortage and register facts side by side with no forecast (direction A, second feature). The roadmap was revised after two external reviews (direction A: medicine intelligence; direction B: simulated stock impact, needs a constitution amendment). Waiting for approval.
- **Feature 017** (21 Nov, night): a read-only, versioned medicine intelligence API (`/api/v1`) for other software, with an optional API key. Waiting for approval.
- **Constitution 1.2.0 and feature 019** (21 Nov, night): the team agreed to a hospital pharmacy direction. The constitution now allows one simulated hospital pharmacy, pharmacist-configured medicine interests (not stock), e-mail to simulated addresses through a local outbox only, and steps and settings recorded with initials. Feature 019 adds the Hospital Pharmacy page and a daily digest of Fimea shortage reports for the medicines the pharmacy follows, with review and communication steps. Checked on real data (68 items for the example interests). Waiting for approval.
- **Feature 018** (21 Nov, night): portfolio release: architecture and data-flow diagrams, a 15-minute guided demo on simulated data with a tool that builds the demo database, and a limitations and safety statement. Waiting for approval.
- **Other**: navy and green colour palette; a comparison helper (`backend/tools/compare_releases.py`) for later real releases; new gold logo; a fix for the error when a new database's first requests arrive together; GitHub Actions CI on every push; `docs/roadmap.md`, covering the course plan and a possible pharmacy direction.

### Current Status

- Features 001–008 are done and approved; 009–019 wait for approval.
- 379 backend and 134 frontend tests pass; every push is checked by CI.
- The app runs on simulated records. Real Fimea data is kept in a separate database that is not committed.

### Next Steps

1. Check the CI run on GitHub after the next push.
2. When Fimea publishes the next release, run `backend/tools/compare_releases.py` and add the result to the validation report and the README's "remaining validation".
3. Try features 009–019 with the guided demo (`docs/demo-guide.md`) and the real-data demo, and approve them.
4. Plan 5–8 pharmacist interviews, including hospital pharmacists about the daily digest (`docs/roadmap.md` §2.1, §2.4).
5. Keep this log updated every week.

## Week 49 (2026-11-30 – 2026-12-06)

- **Final sprint fixes** (30 Nov): features 009–016 approved by the team; two tests now compare paths in POSIX form so they also pass on Windows; the frontend lockfile was updated with `npm audit fix` (`undici`, used only through `jsdom` in tests); the leftover `feature-004-t001-t006.patch` was removed.
- **Second real-data validation** (30 Nov): Fimea's 2026-11-30 release was downloaded with "Check for new Fimea release" and compared with 2026-11-21; every automatic release check passed (197 changed, 10 removed, 119 new packages), and the first pair gave the same figures again. Report: `docs/validation/2026-11-30-real-release-comparison.md`.
- **Real-data demo helper** (30 Nov): `backend/tools/make_real_demo.py` builds a separate demo database with review cases from the newest real change, using fictional records with real public package IDs (README, "Demo with review cases from real data").
- **Start script** (30 Nov): `start.bat` starts the backend (demo, real or test data) and the frontend in two windows and opens the app.
- **Features 017–019 merged** (30 Nov): the read-only medicine intelligence API (017), the hospital pharmacy daily digest with constitution 1.2.0 (019) and the portfolio release (018) were committed locally on 21 Nov but not pushed; the team approved them, and they were brought onto `main` after today's changes (pull request).
- **GitHub Codespaces** (30 Nov): "Open in GitHub Codespaces" in the README starts the app in the browser with the synthetic test releases (`.devcontainer/`).
- **Review page polish** (30 Nov), after usability feedback: counts of the shown cases by review status, a "Go to review" link from the case heading, no text smaller than 13 px, and demo records labelled with the medicine's name from the catalogue. The layout, statuses and scope stay as they were.
- **Teal theme and folded technical details** (30 Nov), at Oli's request after usability feedback: the palette moves from navy to deep teal (FR-009 revised), and each source's raw file, checksum, record locator, retrieval time and release reference, and the basis of the source order, open from "Technical details" (feature 003, scenario 4 revised). Nothing is removed; text contrast meets WCAG AA.
- **Usability fixes from a review of all pages** (30 Nov): the shortage page says when the automatic update is in progress, did not finish or failed (with the reason) instead of "not completed"; the published K and E letters show their meaning; the hospital pharmacy says "Simulated e-mail outbox" and "Saved to outbox" instead of suggesting real e-mail; the product name above each page title is larger, with a capsule mark.
- **Livelier sidebar** (30 Nov): each link is a bordered bar, and a golden pill slides to the current page, placed by measuring the link so it lines up at any font or zoom; larger logo, text and icons; a deep-teal gradient with a soft capsule glow; a small movement on hover. Page titles are bronze-gold. Motion is off when the system asks for reduced motion; navigation, links and keyboard behaviour are unchanged.
- **Docs follow the new design** (30 Nov): the five demo screenshots retaken from `backend/tools/demo_data.py`, the README and demo guide updated, the gold and bronze colours recorded in feature 003's FR-009, and a 15 s frontend test time limit for slower Windows machines.
- **Page header art** (30 Nov): a small original illustration of medicine bottles, a tablet blister strip and capsules in the top right corner of every page (no stock photo, so no licence or brand issues), and a larger product name with its capsule mark.
- **Medicine names stand out** (30 Nov): every medicine name is blue in a serif font (Source Serif 4, bundled so it looks the same offline and on any computer), on Open Review Cases, the Medicine Catalogue, Medicine Shortages and Hospital Pharmacy. Names are not links and are never underlined, so they cannot be mistaken for one.
- **Docs** (30 Nov): README test counts updated (391 backend, 141 frontend); the roadmap gets "Authentication (planned)": single sign-on, an audit log and one API key per client.
- Features 001–019 are done and approved.
