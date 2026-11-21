r"""Build a synthetic demo database for a guided demo (feature 018).

Everything comes from the simulated fixtures in tests/fixtures/ and the
simulated medication records in backend/seed/: no Fimea download and no real
data. The script runs the application's own workflows (ingestion, shortage
update, quality checks and package histories, hospital pharmacy digest), so
the demo shows what the code does, not hand-made rows.

Usage, from the project root:

    python backend/tools/demo_data.py            # builds backend/data/demo/
    python backend/tools/demo_data.py --force    # replaces it

Then start the backend on the demo data (PowerShell):

    $env:DATABASE_URL="sqlite:///backend/data/demo/demo.sqlite3"
    $env:SOURCE_RELEASE_STORAGE_DIR="backend/data/demo/source-releases"
    $env:DIGEST_OUTBOX_DIR="backend/data/demo/outbox"
    $env:DAILY_UPDATE_TIME="off"
    uvicorn backend.src.main:app

The guided demo is docs/demo-guide.md.
"""

import argparse
import json
import os
import shutil
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
RELEASES = ROOT / "tests" / "fixtures" / "fimea-basic-register"
SHORTAGES = ROOT / "tests" / "fixtures" / "fimea-shortages"

# The two releases are compared; the shortage files follow each other.
RELEASE_FILES = ("prior-release.xml", "current-release.xml")
SHORTAGE_FILES = ("shortages.txt", "shortages-later.txt")
DEMO_INTERESTS = (
    ("VNR", "SIM-VNR-200", "Fictional demo: followed by VNR SIM-VNR-200"),
    ("VNR", "SIM-VNR-500", "Fictional demo: followed by VNR SIM-VNR-500"),
)


def _prepare(out: Path, force: bool) -> None:
    if out.exists():
        if not force:
            sys.exit(f"{out} exists. Use --force to replace it.")
        shutil.rmtree(out)
    out.mkdir(parents=True)
    os.environ["DATABASE_URL"] = f"sqlite:///{(out / 'demo.sqlite3').as_posix()}"
    os.environ["SOURCE_RELEASE_STORAGE_DIR"] = str(out / "source-releases")
    os.environ["DIGEST_OUTBOX_DIR"] = str(out / "outbox")
    os.environ["DAILY_UPDATE_TIME"] = "off"
    os.environ.pop("SIMULATED_MEDICATION_RECORDS_PATH", None)


def build(out: Path, force: bool = False) -> dict:
    _prepare(out, force)
    sys.path.insert(0, str(BACKEND))
    os.chdir(ROOT)  # default paths in the configuration are relative to the repository

    from fastapi.testclient import TestClient

    from src.main import app
    from src.services.medicine_shortages import update_shortages
    from src.workflows.hospital_digest import generate_and_deliver
    from src.workflows.release_quality import backfill_release_pairs

    now = datetime.now(UTC).replace(microsecond=0)
    summary: dict = {}
    with TestClient(app) as client:
        for offset, name in enumerate(RELEASE_FILES):
            response = client.post(
                "/api/source-releases/ingest",
                files={"file": ("Perusrekisteri.xml", (RELEASES / name).read_bytes())},
                data={
                    "sourceName": "Fimea Basic Register",
                    "sourceReleaseReference": json.dumps(
                        {"value": f"demo-{name}", "evidenceClass": "VERIFIED"}
                    ),
                    "retrievedAt": (now - timedelta(hours=2 - offset)).isoformat(),
                },
            )
            response.raise_for_status()

        for offset, name in enumerate(SHORTAGE_FILES):

            def download(url, max_bytes, target, name=name):
                data = (SHORTAGES / name).read_bytes()
                target.write(data)
                return len(data)

            moment = now - timedelta(hours=1 - offset)
            update_shortages(
                store=app.state.store,
                config=app.state.source_release_config,
                download=download,
                now=lambda moment=moment: moment,
            )

        summary["backfill"] = backfill_release_pairs(app.state.store)
        client.get("/api/hospital-pharmacy")  # seeds the simulated pharmacy
        for kind, value, label in DEMO_INTERESTS:
            client.post(
                "/api/hospital-pharmacy/interests",
                json={"kind": kind, "value": value, "label": label, "initials": "DEMO"},
            ).raise_for_status()
        digest = generate_and_deliver(app, trigger="SCHEDULE", now=now)
        summary["digest"] = {
            "counts": digest["counts"],
            "sourceStatus": digest["sourceStatus"],
            "deliveries": [d["status"] for d in digest["deliveries"]],
        }
        cases = client.get("/api/open-review-cases").json()
        summary["openCases"] = len(cases)
        summary["shortages"] = client.get("/api/shortages").json().get("total")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default="data/demo", help="folder, relative to backend/")
    parser.add_argument("--force", action="store_true", help="replace an existing folder")
    args = parser.parse_args()
    out = Path(args.out)
    out = (out if out.is_absolute() else BACKEND / out).resolve()
    summary = build(out, args.force)
    print(f"Demo data in {out}")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
