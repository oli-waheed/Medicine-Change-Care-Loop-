# Feature 017: Implementation Plan

- `backend/src/api/intelligence_v1.py`: router with `require_api_key` dependency; envelope builder; endpoints reuse the catalogue service, `LinkIndexCache` and `links_for` (015), `supply_signals` and `StoredShortageFiles` (016), package history (013) and quality checks (010/014).
- `config.py`: `api_key` from `MEDICINE_API_KEY`.
- `PipelineStore.package_history_changes()`: filtered, counted, paged query over recorded events.
- Scope guard: six GET operations. Contract: `contracts/intelligence-api.md`.
- Tests: `tests/integration/intelligence-api/`.
