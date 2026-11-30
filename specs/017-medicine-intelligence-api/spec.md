# Feature 017: Read-only Medicine Intelligence API (version 1)

**Status:** Approved specification (requested by Oli on 2026-11-21: roadmap direction A, third feature; team agreed)
**Branch:** feature/medicine-intelligence-api

## 1. Objective

Offer the app's medicine intelligence to other software through a stable, versioned, documented, read-only interface — the base for the dispensing-time check of roadmap §3.2 B: a pharmacy system asks about one VNR or package, and gets medicine information only.

## 2. Scope

### In scope
- `/api/v1` endpoints: index, by VNR, by package, recorded changes (paged), shortage rows (paged), release quality checks.
- One envelope for every answer: API version, time, the catalogue release and shortage file used, licence and attribution, notice, data.
- An optional API key (`MEDICINE_API_KEY`, header `X-API-Key`) suitable for a prototype.

### Out of scope
- Receiving or returning patient or prescription data; any write operation; accounts, rate limits, production hosting.
- Any statement of clinical significance, interchangeability or availability.

## 3. Requirements

- **FR-001** Every `/api/v1` answer MUST use the envelope `apiVersion`, `generatedAt`, `source.catalogueRelease`, `source.shortageFile`, `licence`, `attribution`, `notice`, `data`.
- **FR-002** `GET /api/v1/vnr/{vnr}` MUST return the packages with that VNR, the shortage status and rows (with day counts, as feature 016) and up to 20 recorded changes of those packages, newest first; 404 `VNR_NOT_FOUND` when neither the release nor the shortage file has the VNR; 503 without a catalogue release.
- **FR-003** `GET /api/v1/packages/{pakkaustunnus}` MUST return the package's fields, up to 20 recorded changes, supply facts and link-group counts (features 013, 015, 016).
- **FR-004** `GET /api/v1/changes` MUST page all recorded package changes (`since` YYYY-MM-DD, `kind`, `page`, `pageSize` ≤ 200), newest release first, with changed field names and clean-up labels; invalid parameters give 422.
- **FR-005** `GET /api/v1/shortages` MUST page the active shortage file's rows as published (`vnr`, `valid` filters) with catalogue package IDs; 503 without a stored file. `GET /api/v1/quality-checks` MUST list the stored checks.
- **FR-006** When `MEDICINE_API_KEY` is set, every `/api/v1` request without the same `X-API-Key` MUST get 401 (constant-time comparison); other app endpoints are unaffected. The index states the authentication in use.
- **FR-007** The API MUST be read-only and listed in the backend scope guard; OpenAPI documentation at `/docs` covers it.

## 4. Acceptance criteria

1. Synthetic data: every endpoint answers with the envelope and the expected data; unknown records give 404, bad parameters 422; without a release 503.
2. With a key configured, requests without it or with a wrong one get 401; with it, 200.
3. Real data: `GET /api/v1/vnr/550343` answers in under 0.01 s once the catalogue is loaded (about 14 s for the first request after a restart); `/api/v1/changes` pages the 2,918 recorded events.
4. All tests, lint and format pass.
