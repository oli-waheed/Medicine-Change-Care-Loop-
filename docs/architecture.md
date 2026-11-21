# Architecture and Data Flow

Medicine Change Care Loop is a local prototype: one FastAPI backend with a
SQLite database and a folder of immutable source files, and one React
single-page frontend. Everything runs on one machine. Diagrams use Mermaid,
which GitHub renders.

## 1. System context

```mermaid
flowchart LR
    fimea["Fimea open data<br/>Perusrekisteri.xml (Basic Register)<br/>Shortages.txt (shortages)"]
    seed["Simulated medication records<br/>backend/seed/*.json"]
    subgraph app["Medicine Change Care Loop (local)"]
        backend["FastAPI backend<br/>daily update, ingestion,<br/>comparison, cases, digest"]
        db[("SQLite<br/>cases, steps, history,<br/>checks, digests")]
        files[("Source files<br/>stored once per checksum")]
        outbox[("Local outbox<br/>.eml files")]
        frontend["React frontend<br/>6 pages"]
    end
    pharmacist(["Pharmacist<br/>(reviewer)"])
    other(["Other software<br/>(read-only /api/v1)"])

    fimea -- "HTTPS download<br/>daily or on request" --> backend
    seed --> backend
    backend <--> db
    backend <--> files
    backend --> outbox
    frontend -- "JSON over /api" --> backend
    pharmacist --> frontend
    other -- "X-API-Key (optional)" --> backend
```

Nothing leaves the machine except the downloads from Fimea. The outbox is a
folder; no mail is sent. There is no patient data: medication records are
simulated, and the hospital pharmacy and its recipients are simulated.

## 2. Basic Register: from a release to review cases

```mermaid
flowchart TD
    dl["Download or upload<br/>Perusrekisteri.xml"] --> cap["Capture<br/>SHA-256 checksum; stored once;<br/>each retrieval time recorded"]
    cap --> norm["Normalise (streamed, ET.iterparse)<br/>every field keeps state:<br/>value / empty / missing / none"]
    norm --> order["Order by the file's own Ajopvm<br/>(VERIFIED, else ordering unknown)"]
    order --> base{"Newer than the<br/>comparison baseline?"}
    base -- no --> keep["Kept as history only"]
    base -- yes --> cmp["Compare package by package<br/>(Pakkaustunnus is the key)"]
    cmp --> det["Detected changes<br/>FIELDS_CHANGED / NO_LONGER_PRESENT<br/>+ clean-up labels (008)"]
    det --> match["Match to simulated records<br/>MATCHED / NO_MATCH / AMBIGUOUS"]
    match --> out["Outcome stored for every change"]
    match -- MATCHED --> case["One review case per change and record<br/>status NEW, with prior and current evidence"]
    cmp --> qc["Release quality check (010, 014)<br/>order, IDs, completeness, structure"]
    cmp --> hist["Package history events (013)"]
    cmp --> newbase["The release becomes the baseline<br/>and the catalogue release (004)"]
```

Evidence honesty runs through every step: values are shown as the source
records them, with their state, and the release date, file name, checksum and
retrieval time of both releases travel with each case. If a stored file is
later removed, the case says its evidence is no longer available.

## 3. Shortages and the daily update

```mermaid
sequenceDiagram
    autonumber
    participant Clock as Daily update (DAILY_UPDATE_TIME)
    participant S as Shortage service
    participant R as Release check
    participant Q as Backfill
    participant H as Hospital digest
    participant DB as SQLite / files
    Clock->>S: download Shortages.txt
    S->>DB: store once per checksum, compare with the previous file
    S->>DB: shortage review cases for packages of simulated records (007)
    Clock->>R: download Perusrekisteri.xml
    R->>DB: ingest as in section 2 (if new)
    Clock->>Q: missing quality checks and package histories (at most 3 pairs)
    Clock->>H: make the day's digest, write e-mails to the outbox (019)
    Clock->>DB: record the run and its outcome
```

The run is recorded per day, so a restart does not repeat it. The same jobs
are available as buttons: **Update shortage data**, **Check for new Fimea
release** and **Generate today’s digest**.

## 4. Review: the care loop

```mermaid
stateDiagram-v2
    [*] --> NEW: case created
    NEW --> IN_PROGRESS: Mark in progress
    NEW --> REVIEWED_NO_ACTION: Reviewed – no action needed (note)
    NEW --> REVIEWED_FOLLOW_UP: Reviewed – follow-up needed (note)
    IN_PROGRESS --> REVIEWED_NO_ACTION
    IN_PROGRESS --> REVIEWED_FOLLOW_UP
    REVIEWED_NO_ACTION --> IN_PROGRESS: Reopen (note)
    REVIEWED_FOLLOW_UP --> IN_PROGRESS: Reopen (note)
```

Only a person's recorded step changes a case's status; every step carries
initials and is appended, never edited. Nothing closes a case automatically.

## 5. Hospital pharmacy digest (feature 019)

```mermaid
flowchart LR
    interests["Medicine interests<br/>(ATC prefix, substance code, VNR)<br/>set by pharmacists"] --> build
    short["Active and previous<br/>shortage files"] --> build
    cat["Catalogue release<br/>VNR → packages, substances"] --> build
    build["build_digest<br/>NEW / CHANGED / ENDED / ONGOING / LISTED<br/>same-substance products: Same / Differs"] --> store[("Digest stored once<br/>(ID from its inputs)")]
    store --> page["Hospital Pharmacy page<br/>steps: Reviewed / Communicated /<br/>No communication needed"]
    store --> provider["NotificationProvider<br/>LocalOutboxProvider only"] --> outbox[(".eml per simulated recipient<br/>status, attempts ≤ 3")]
```

## 6. Code map

| Layer | Folder | Main modules |
|---|---|---|
| API (FastAPI routers) | `backend/src/api/` | `open_review_cases`, `review_cases`, `source_release_ingestion`, `latest_release_check`, `medicine_catalogue`, `medicine_shortages`, `daily_updates`, `source_history`, `exports`, `intelligence_v1`, `hospital_pharmacy` |
| Workflows | `backend/src/workflows/` | `ingest_release_file`, `ingestion_to_review`, `release_quality`, `hospital_digest` |
| Services | `backend/src/services/` | capture, normalisation, change detection, matching, case creation, `pipeline_store` (SQLAlchemy), catalogue, links (015), supply signals (016), package history (013), quality checks (010/014), shortages, digest, notifications |
| Domain | `backend/src/domain/` | `SourceField` (value with state and attributes), `MedicineSnapshot`, detected change, review case, case status event, evidence classes |
| Persistence | `backend/src/models/` | 17 tables, created on start; new nullable columns are added automatically |
| Frontend | `frontend/src/` | `app/` (shell, navigation, last visit), `pages/` (one folder per page), `test/` (fixtures captured from the real backend) |
| Tests | `tests/` | unit, contract (clinical-scope guard, simulated-data guard), integration (one folder per feature) |
| CI | `.github/workflows/ci.yml` | backend tests and Ruff; frontend tests, Oxlint, Prettier and build, on every push |

## 7. Design decisions

| Decision | Why |
|---|---|
| Package ID (`Pakkaustunnus`) is the only match key | It is the register's stable package identity; names and VNRs change (a VNR change is itself reported as a change). |
| Store every source file once, by checksum | Evidence can be shown and re-checked later; unchanged daily downloads cost no space. |
| Keep a field's state (value, empty, missing, none) | "Not in the source" and "empty in the source" mean different things to a reviewer. |
| Release order from the file's own `Ajopvm` | Download time is not the publication order. |
| The backend's daily update is the only scheduler | One place to look; the n8n workflow is kept but switched off (decision T016). |
| SQLite and in-memory catalogue | A course prototype on one machine; a real release reads in about 12 s and 400 MB (feature 009). |
| Steps and settings recorded with initials | Accountability without accounts; real identities are a pilot requirement (roadmap §3.3). |
| Guards as tests | The clinical-scope and simulated-data rules are checked on every run, so they cannot drift. |
