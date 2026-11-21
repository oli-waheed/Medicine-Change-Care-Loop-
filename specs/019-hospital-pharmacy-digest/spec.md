# Feature 019: Hospital Pharmacy Daily Medicine Availability Digest

**Status:** Approved specification (requested by Oli on 2026-11-21 after a friend's pharmacy-first proposal; the team agreed, and the constitution was amended to 1.2.0 the same day)
**Branch:** feature/hospital-pharmacy-digest

## 1. Objective

Give a hospital pharmacy one daily overview of Fimea's shortage reports for the medicines it follows, so that pharmacists can review each report, record what they did and tell the hospital departments that need to know. The pharmacy, its recipients and its departments are simulated.

The pharmacy is the user organisation, not individual doctors: in Finnish hospitals the pharmacy follows medicine availability and informs the wards, and doctors are reached through it.

## 2. Scope

### In scope
- One simulated hospital pharmacy with a name, simulated e-mail recipients and an on/off switch for the daily e-mail.
- **Medicine interests** configured by pharmacists: ATC code prefixes, active-substance codes (Aine id) or VNRs, each with a label. Three examples are seeded (ATC C01, L01, N01).
- A **daily digest**, made once a day by the backend's daily update (feature 006) after the downloads, or on request: Fimea shortage rows whose VNR belongs to a catalogue package matching an interest, sorted into new, changed, ended and ongoing compared with the previous shortage file ("listed" when there is no earlier file).
- For each item: the published row (and the previous row for changes), the catalogue packages with that VNR, the interests it matches, and up to 20 other products with the same active-substance codes with their strength, form and route marked "Same" or "Differs".
- A source status: **current** when a shortage file was downloaded within 36 hours, a catalogue release exists and interests are configured; otherwise **not current**, with the reasons.
- **Review and communication steps** on each item: Reviewed; Communicated (to a named department); No communication needed (with a note). Each step carries initials and an optional note and is append-only.
- An **e-mail** per recipient, written as an `.eml` file to a local outbox folder; delivery status, attempts (at most 3) and errors are recorded; failed deliveries of the last 7 digests are retried by the next run.
- A **Hospital Pharmacy** page (`/hospital-pharmacy`) for all of this, and a log of configuration changes with initials.

### Out of scope (constitution 1.2.0)
- Hospital stock or inventory, orders and supplier deliveries.
- Real e-mail addresses or a real mail service; real departments or staff.
- Patient data of any kind.
- Ranking, prioritising, recommending, or naming one product as usable in place of another; any statement of clinical consequence.
- User accounts and authentication (initials only, as in feature 007), production deployment.

## 3. Requirements

- **FR-001** The system MUST keep one simulated pharmacy (seeded on first use) with name, recipients and an enabled flag. Recipients MUST be simulated addresses only (ending in `.invalid` or `.example`, or at `example.com`, `example.org`, `example.net`); others are refused with 422.
- **FR-002** Pharmacists MUST be able to add and remove medicine interests (ATC prefix, active-substance code, VNR) with a label. Each settings change and each interest added or removed MUST be recorded with initials (1–10 letters) and time.
- **FR-003** A digest MUST match a shortage row to the interests through the catalogue packages with the row's VNR, and MUST sort items into NEW, CHANGED (with changed columns), ENDED, ONGOING, or LISTED when no previous file exists.
- **FR-004** A digest MUST be identified by its date, the shortage files, the catalogue release, the interests and the algorithm version; it is stored once and never rewritten. A second request on the same day with the same inputs returns the stored digest.
- **FR-005** Each item MUST show other products with exactly the same active-substance codes (verified link, feature 015) with "Same"/"Differs" for strength, form and route, capped at 20, and MUST say when the link cannot be made. Nothing MUST name a product as preferred or usable instead.
- **FR-006** The digest MUST state whether its sources are current and why not, and MUST carry the notice that it does not show hospital stock and that a medicine not listed is not shown to be available.
- **FR-007** Steps MUST follow these rules: COMMUNICATED needs a department; NO_COMMUNICATION_NEEDED needs a note; a department is recorded only with COMMUNICATED; every step needs initials. Steps are append-only and never change a review case.
- **FR-008** The e-mail MUST be written only through the notification provider interface; the prototype's only provider writes to a local outbox. Delivery status, attempts, time and error MUST be recorded per digest and recipient; at most 3 attempts.
- **FR-009** The daily update MUST make and deliver the day's digest after the source downloads, and record the outcome in its run.
- **FR-010** The Hospital Pharmacy page MUST show the digests, the selected digest by group, steps and the step controls, interests, settings, deliveries and recorded changes; it MUST pass the application scope guard (only the listed controls, no clinical wording, no form element).

## 4. Acceptance criteria

1. Synthetic data, two shortage files: the digest lists one new, one changed (estimated end 2099-02-15 → 2099-03-31) and one ended item for a fictional ATC-style interest (Z01); the e-mail is in the outbox with the counts in its subject.
2. A real address is refused; an interest without initials is refused; a communication step without a department is refused with a readable message.
3. A failing provider leaves the delivery FAILED with its error, and the next run retries it until 3 attempts.
4. Real data (releases 2026-10-06 and 2026-11-21, shortage file of 2026-11-21): the digest for the example interests is made, CURRENT, and its e-mail is written.
5. The page works from 320 px to 1440 px without horizontal page overflow, and text meets WCAG 2.2 AA contrast.
6. All tests, lint and format pass.

## 5. Deviation from feature 007

Digest steps are stored separately from review-case status events. A digest item is about a medicine the pharmacy follows, not about a simulated medication record, so it is not a review case. The steps follow the same rules as feature 007: initials, notes, append-only history, and nothing changes automatically.
