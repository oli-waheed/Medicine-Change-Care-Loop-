# Feature 018: Implementation Plan

- `backend/tools/demo_data.py`: sets `DATABASE_URL`, `SOURCE_RELEASE_STORAGE_DIR`, `DIGEST_OUTBOX_DIR` and `DAILY_UPDATE_TIME=off` before importing the app; ingests `prior-release.xml` then `current-release.xml` through `POST /api/source-releases/ingest`; runs `update_shortages` with `shortages.txt` then `shortages-later.txt` read from disk in place of the download; runs `backfill_release_pairs`; adds two fictional VNR interests and runs `generate_and_deliver`. Output folder `backend/data/demo/` (git-ignored).
- Test: `tests/integration/demo-data/test_demo_data.py` runs the tool in a subprocess (a fresh interpreter, so its own configuration is used).
- Documents: `docs/architecture.md`, `docs/limitations-and-safety.md`, `docs/demo-guide.md`; screenshots in `docs/images/` taken with Playwright at 1280×800 on the demo data and reduced to 128 colours.
- README: links in a new "Documentation" section; repository structure; test counts. Roadmap: 018 built.
