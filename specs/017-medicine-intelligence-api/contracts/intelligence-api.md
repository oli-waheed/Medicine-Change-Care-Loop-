# Contract: Medicine intelligence API v1 (feature 017)

All endpoints are GET, read-only and JSON. If `MEDICINE_API_KEY` is set, send it as `X-API-Key`; otherwise 401 `API_KEY_REQUIRED`.

## Envelope

```json
{
  "apiVersion": "1.0",
  "generatedAt": "2026-11-21T17:13:16+00:00",
  "source": {
    "catalogueRelease": { "releaseId": "sha256-…", "releaseDate": "2026-11-21" },
    "shortageFile": { "captureReference": "sha256-…", "lastRetrievedAt": "2026-11-21T10:00:00+00:00" }
  },
  "licence": "CC BY 4.0",
  "attribution": "Source: Basic register for medicinal products and shortage data, Finnish Medicines Agency Fimea, CC BY 4.0. Comparisons and links are this project's, not Fimea's.",
  "notice": "Medicine information only. No patient data is received or returned. …",
  "data": {}
}
```

## Endpoints

| Path | `data` |
|---|---|
| `/api/v1` | `authentication`, `endpoints`, `documentation` |
| `/api/v1/vnr/{vnr}` | `vnr`, `packages[]`, `shortageStatus` (`LISTED`/`NOT_LISTED`/`NO_FILE`/`NO_VNR`), `shortageRows[]` (feature 016 rows with day counts), `recentChanges[]` |
| `/api/v1/packages/{pakkaustunnus}` | `package`, `recentChanges[]`, `supply` (`status`, `vnrs`, `current`, `listings`, `register`, `related`), `links[]` (`id`, `certainty`, `total`) |
| `/api/v1/changes?since=&kind=&page=&pageSize=` | `total`, `page`, `pageSize`, `items[]` |
| `/api/v1/shortages?vnr=&valid=&page=&pageSize=` | `total`, `page`, `pageSize`, `items[]` (row as published + `packages`) |
| `/api/v1/quality-checks` | `items[]` (feature 010/014 checks) |

Package: `pakkaustunnus`, `vnr`, `productReference`, `name`, `strength`, `form`, `atc`, `packageSizeText`, `onMarket` (source values with `state`, `value`, `attributes`). Change: `pakkaustunnus`, `priorReleaseDate`, `currentReleaseDate`, `kind` (`FIELDS_CHANGED`/`NO_LONGER_PRESENT`/`NEWLY_PRESENT`), `changedFields[]`, `cleanupLabel`.

Errors: 404 `VNR_NOT_FOUND` / `PACKAGE_NOT_FOUND`; 422 invalid parameters; 503 `CATALOGUE_UNAVAILABLE` / `SHORTAGES_UNAVAILABLE`.
