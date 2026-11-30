# Contract: Hospital Pharmacy API (feature 019)

Base path `/api/hospital-pharmacy`. JSON. Errors: `{"detail": {"code", "message"}}`; 422 for invalid input (`INVALID`, `INVALID_INITIALS`, `INVALID_STEP`), 404 for unknown IDs (`INTEREST_NOT_FOUND`, `DIGEST_NOT_FOUND`, `ITEM_NOT_FOUND`).

| Method | Path | Body / query | Answer |
|---|---|---|---|
| GET | `` | – | Overview: `pharmacy {pharmacyId, name, recipients, enabled, updatedAt, updatedBy}`, `interests[]`, `configurationChanges[]` (newest 20), `notice` |
| PUT | `` | `{name, recipients[], enabled, initials}` | Overview. Recipients must be simulated addresses. |
| POST | `/interests` | `{kind: ATC_PREFIX\|SUBSTANCE_CODE\|VNR, value, label, initials}` | 201, overview |
| DELETE | `/interests/{interestId}` | `?initials=` | Overview |
| GET | `/digests` | – | `{digests: [{digestId, digestDate, createdAt, trigger, sourceStatus, counts}]}` newest first |
| GET | `/digests/{digestId}` | – | The stored digest with `steps[]` and `deliveries[]` |
| POST | `/digests/generate` | – | `{digestId, created, sourceStatus, counts, deliveries: [{recipient, status, attempts}]}` (attempts made by this call) |
| POST | `/digests/{digestId}/items/{itemId}/steps` | `{step: REVIEWED\|COMMUNICATED\|NO_COMMUNICATION_NEEDED, initials, department?, note?}` | 201, the step |
| GET | `/deliveries` | – | `{deliveries: [{deliveryId, digestId, recipient, status: SENT\|FAILED, attempts, lastAttemptAt, sentAt, error, outboxFile}]}` |

## Digest

`{digestId, digestDate, createdAt, algorithmVersion: "019.1", sourceStatus: CURRENT|NOT_CURRENT, sourceProblems[], source {catalogueRelease, shortageFile, previousShortageFile}, interests[], counts {NEW, CHANGED, ENDED, ONGOING, LISTED}, notice, pharmacyName, recipients[], trigger, items[]}`

Item: `{itemId, vnr, kind, changedColumns[], row, previousRow, packages[{pakkaustunnus, productReference, name, strength, form, packageSizeText}], matchedInterests[], sameSubstance {certainty, basis, total, items[{productReference, name, strength, form, routes[], sameStrength, sameForm, sameRoute, packageCount}]}, uncertain[]}`. Source values keep the `{state, value, attributes}` form of the catalogue.

## E-mail

Subject `Daily medicine availability digest - <pharmacy> - <date>`, with ` - SOURCE NOT CURRENT` when applicable. Plain text: counts, the new, changed and ended items, the notice, sources with licence and attribution, and a link `<APP_BASE_URL>/hospital-pharmacy?digest=<digestId>`. Written by `LocalOutboxProvider` as `<recipient>-<hash>.eml` in `DIGEST_OUTBOX_DIR`.
