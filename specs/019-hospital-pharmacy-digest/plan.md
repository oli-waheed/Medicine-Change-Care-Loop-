# Feature 019: Implementation Plan

## Constitution check

Amended to **1.2.0** (MINOR) on 2026-11-21 with the team's agreement: a simulated hospital pharmacy may be the user organisation; pharmacist-configured medicine interests (not inventory); a local outbox to simulated addresses only; configuration writes and steps recorded with initials. Inventory integration, real e-mail, real patient data, substitution and deployment stay out of scope.

## Backend

- `models`: `HospitalPharmacyRow`, `MedicineInterestRow`, `ConfigurationChangeRow`, `DailyDigestRow` (payload JSON, stored once), `DigestStepRow`, `DigestDeliveryRow`. New tables are created by `create_all`.
- `services/hospital_digest.py`: validation of interests and recipients; `build_digest()` (pure; uses the `LinkIndex` of feature 015 and the stored shortage files of feature 016); `digest_email()` (plain text; ongoing items counted, not listed).
- `services/hospital_store.py`: `HospitalPharmacyStore` (seed, settings, interests, change log, digests, steps, deliveries).
- `services/notifications.py`: `NotificationProvider` protocol and `LocalOutboxProvider` (`.eml` files in `DIGEST_OUTBOX_DIR`, default `<storage>/../outbox`). A real provider is a later, separate decision.
- `workflows/hospital_digest.py`: `generate_and_deliver()` (store once, deliver to the digest's recipients, retry the last 7 digests, at most 3 attempts).
- `api/hospital_pharmacy.py`: nine operations (contract: `contracts/hospital-pharmacy-api.md`), added to the backend scope guard.
- `api/daily_updates.run_daily_jobs`: makes the digest after the downloads and backfill; outcome `hospitalDigest`.
- `config.py`: `DIGEST_OUTBOX_DIR`, `APP_BASE_URL` (link in the e-mail, default `http://localhost:5173`).

## Frontend

- `pages/hospital-pharmacy/`: `hospitalPharmacyApi.ts`, `HospitalPharmacyPage.tsx/.css`. The page opens the digest named in `?digest=` (the e-mail's link), otherwise the newest.
- Navigation: **Hospital Pharmacy** before About the Data; `PharmacyIcon`.
- Scope guard (`App.scope.test.tsx`): a "hospital" mode lists the page's buttons, inputs, text areas and select; on load the page only reads.

## Test data

`tests/fixtures/fimea-basic-register/links-release.xml` gained fictional ATC-style codes (Z01AA, Z01AB, Z02AX; Z is not a real ATC main group, so the fixture keeps the "no real ATC codes" rule). The tests add a Z01 interest; the seeded examples C01, L01, N01 are for real data. Frontend fixture `hospitalPharmacyResponses.json` is captured from the real backend with that release and two synthetic shortage files; the 015/016 fixtures were recaptured (release ID only).
