# Guided Demo (about 15 minutes)

This demo runs entirely on **simulated data** built from the test fixtures, so
it can be shown anywhere, offline, with nothing real on screen. For a demo
with real Fimea data, see "Running with real Fimea data" in the README; keep
that database outside the repository.

## 1. Prepare (once, about a minute)

From the project root, in PowerShell (with the virtual environment active):

```powershell
python backend\tools\demo_data.py --force
$env:DATABASE_URL="sqlite:///backend/data/demo/demo.sqlite3"
$env:SOURCE_RELEASE_STORAGE_DIR="backend/data/demo/source-releases"
$env:DIGEST_OUTBOX_DIR="backend/data/demo/outbox"
$env:DAILY_UPDATE_TIME="off"
uvicorn backend.src.main:app
```

These variables last until the window is closed; open a new window to go back
to your normal database.

In a second window, from the `frontend` folder: `npm run dev`, then open
<http://localhost:5173>.

`demo_data.py` runs the app's own workflows on the fixtures: two Basic Register
releases (`prior-release.xml` → `current-release.xml`), two shortage files
(`shortages.txt` → `shortages-later.txt`), the release quality check, package
histories and the hospital pharmacy's digest for two fictional VNR interests.
It prints a summary: 2 open cases, 2 shortages, a digest with 2 changed items,
and one e-mail written to `backend/data/demo/outbox/`. `DAILY_UPDATE_TIME=off` keeps
the backend from downloading real Fimea data into the demo.

## 2. The story

> Fimea publishes the Basic Register and a shortage file every day. Something
> changes in a medicine a (simulated) patient uses, or a medicine a hospital
> follows goes short. Who notices, with what evidence, and what did they do?

## 3. Walk-through

| # | Page | Do | Point out |
|---|---|---|---|
| 1 | **Open Review Cases** | Open **Fictional Product Amber**. | One case per changed package and matched simulated record. Before and after values, with the field's state ("Field removed" is not the same as "empty"). Both releases' source, date and classification under the evidence; open **Technical details** for the file, checksum and record locator. |
| 2 | | Type initials, press **Mark in progress**, then write a note and press **Reviewed – follow-up needed**. | Only a person's step changes the status; each step is kept with initials and note. The case leaves the queue; **Show reviewed cases** brings it back. |
| 3 | | Open **Fictional Product Cedar**. | A package no longer in the register: its last known values are shown. |
| 4 | | Click **Cases (CSV)**. | Every case and step can be taken to a report (semicolon-separated for Finnish Excel). |
| 5 | **Medicine Catalogue** | Search `SIM-PKG-100` and open it. | The release as the source records it. **Change history** across releases, **Linked records** marked verified, possible or missing, **Supply signals**: facts side by side, no forecast. |
| 6 | **Medicine Shortages** | Read the list. | Fimea's shortage reports as published, matched to packages by VNR. The notice: a medicine not listed is not shown to be available. |
| 7 | **Source History** | Open the release check. | Every stored file with its checksum. The automatic check says **Worth a look** here because the synthetic release is tiny (one of four packages removed is 25 %); with real releases the same pair check passed. It never blocks a release or changes a case. |
| 8 | **Hospital Pharmacy** | Show the digest for today. | Two changed shortage reports for the fictional interests: an estimated end moved (2099-02-15 → 2099-03-31) and a status changed (E → K). Source status **current**, and the notice that this is not stock. |
| 9 | | Type initials, **Record a step** on the first item, enter a department, press **Communicated**. | The step is recorded with initials. **Communicated** needs a department and **No communication needed** needs a note. |
| 10 | | Press **Generate today’s digest**. | "Already made": a digest is stored once per day and input. Show the `.eml` file in `backend/data/demo/outbox/`: simulated address, plain text, link back to the digest, Fimea attribution. |
| 11 | | Under **Settings**, enter a real-looking address and **Save settings**. | Refused: only simulated addresses are accepted. |
| 12 | API | Open <http://localhost:8000/docs> and `GET /api/v1/vnr/SIM-VNR-200`. | The read-only API for other software: medicine information only, with source, licence and attribution in every answer. |
| 13 | **About the Data** | Scroll. | Simulated records, Fimea's licence and the limits. |

## 4. Points to make

- **Evidence first.** Every value can be traced to a stored source file by
  checksum and release date.
- **Human in the loop.** The app detects and shows; people decide and record.
  The guards that keep it that way are tests, run on every push.
- **Honest about uncertainty.** Missing, empty and unavailable are shown
  differently; links are verified, possible or missing; a stale source is said
  plainly.
- **Limits.** See `docs/limitations-and-safety.md`.

## 5. If something goes wrong

| Symptom | Fix |
|---|---|
| `data\demo exists` | Add `--force`, or delete `backend\data\demo`. |
| Pages say they cannot load | Is the backend running on port 8000 with the variables above? |
| The digest says "source not current" | The shortage files were made more than 36 hours ago: run `demo_data.py --force` again. |
| Real Fimea data appears | `DAILY_UPDATE_TIME` was not `off` when the backend started; rebuild the demo. |
