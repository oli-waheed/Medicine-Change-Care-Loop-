# Limitations and Safety Statement

Medicine Change Care Loop is a student software project (Xamk, Software
Development Project 2026). It is a prototype for demonstration and learning.
It is **not** a medical device, not clinical decision support, and not approved
or validated for use in patient care, pharmacy operations or hospital
operations.

## What it does

- Detects differences between successive releases of Fimea's open Basic
  Register and shows them with their source evidence.
- Shows the shortages that marketing authorisation holders report to Fimea,
  as Fimea publishes them.
- Lets a person record that they reviewed a change, with initials and a note.
- For a simulated hospital pharmacy, lists the shortage reports for the
  medicines it follows and records review and communication steps.

## What it does not do

- It does not diagnose, recommend treatment, choose a medicine, or say that
  one product can be used in place of another. Products with the same active
  substance are shown as catalogue links, with differences in strength, form
  and route; that is not a statement of interchangeability.
- It does not decide clinical urgency or significance. A source change is not
  assumed to matter clinically, and no item is ranked or scored.
- It does not predict shortages. Supply signals are facts side by side, not a
  forecast.
- It does not know any stock. A medicine missing from Fimea's shortage file is
  not shown to be available, at a pharmacy, a hospital or a wholesaler.
- It does not close or change a case by itself. Only a person's recorded step
  does, and the history is never edited.

## Data

- **All patient and medication records are simulated.** Test and demo data
  follow the rules in `tests/fixtures/README.md` and are checked by
  `tests/unit/test_simulated_data_guard.py` on every test run.
- The hospital pharmacy, its departments and its e-mail recipients are
  simulated. Only reserved, undeliverable addresses are accepted (`.invalid`,
  `.example`, `example.com/.org/.net`), and e-mails are written to a local
  folder; nothing is sent.
- Fimea data is used under CC BY 4.0. Fimea notes that the register may
  contain individual errors and that it does not guarantee the online data is
  complete or up to date. The shortage file's dates are the companies' reports;
  the end date is an estimate.
- The comparisons, groupings and labels (for example "likely source
  clean-up") are this project's, not Fimea's.

## Known technical limits

- Real-data validation covers one pair of real releases (2026-10-06 and
  2026-11-21) and one real shortage file. Later releases must be compared
  before relying on the change detection
  (`docs/validation/2026-11-21-real-release-comparison.md`).
- The XSD that the XML declares (`Perusrekisteri_Fimea_2022.xsd`) has not been
  available; each release's structure is compared with the previous one
  instead.
- No user accounts or authentication: initials identify the person and are not
  verified. The `/api/v1` key is a simple shared key.
- SQLite on one machine; schema changes other than new nullable columns are not
  migrated.
- The first request after a restart waits about 14 s while a real release is
  read into memory.

## Before any real use

Real use would need, at least: interviews and testing with pharmacists;
authenticated users with roles and an audit trail; legal and regulatory review
(for example the Act on the processing of client data in social and health
care, 703/2023, and the classification of information systems); a decision on
any real mail service and data protection; and production operation
(migrations, backups, monitoring). See `docs/roadmap.md`.

## How the rules are kept

The rules above are written in the project constitution
(`.specify/memory/constitution.md`, version 1.2.0) and checked by tests:

- the **clinical-scope guards** check that every page offers only the listed
  controls, uses no clinical wording (for example "urgent", "recommend",
  "substitute", "dose", "should") and that the backend has only the listed
  operations;
- the **simulated-data guard** checks every fixture and seed file;
- every review step and configuration change needs initials and is appended
  to a history.
