r"""Build and start a demo with review cases from the newest real Fimea change.

Real medication records are out of scope, so real Fimea changes never match a
record and create no review case. This helper shows the review workflow on real
data anyway: it writes FICTIONAL medication records (fictional people, real
public package IDs, no patient data) for a few packages of the newest real
change, and loads the two releases of that change into a separate demo database.

Usage, from the backend folder:

    python tools\make_real_demo.py              # check Fimea, rebuild if needed, start
    python tools\make_real_demo.py --offline    # no Fimea check: start the demo at once
    python tools\make_real_demo.py --rebuild    # build the demo again

1. Starts the backend on the real-data database (data/real, port 8001), runs
   "Check for new Fimea release" and reads the change outcomes of the newest
   release pair. If the demo was already built from that pair, it skips to step 4.
2. Writes the fictional records: one package with a VNR change, up to three other
   changed packages and one package no longer present, each with one record, and
   two records on one more changed package, which the app must treat as AMBIGUOUS.
   Each record is labelled with the medicine's name from the catalogue.
3. Builds data/demo-latest: loads the older release, then the newer one, so the
   newer comparison creates review cases. The real-data database is only read.
4. Starts the backend on the demo database at port 8000 for the frontend.
   Press Ctrl+C to stop it.

Everything is written under backend/data, which Git ignores.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
DATASET = (
    "SIMULATED - fictional medication records with real public package IDs,"
    " local demo only. No patient data."
)


# --- choosing packages and writing records (no I/O) --------------------------------


def _pair(outcome: dict) -> tuple[str, str] | None:
    """(prior, current) Basic Register checksums, or None for other change records.

    Shortage-list changes are stored in the same table and are skipped, and so are
    records from older app versions that lack the source details.
    """
    sources = outcome.get("sources") or {}
    names = " ".join(str((s or {}).get("sourceName", "")) for s in sources.values()).lower()
    if "shortage" in names:  # shortage-list changes share the table (feature 007)
        return None
    prior = (sources.get("prior") or {}).get("checksum")
    current = (sources.get("current") or {}).get("checksum")
    return (prior, current) if prior and current else None


def newest_pair(outcomes: list[dict]) -> list[dict]:
    """The outcomes of the newest compared release pair (the latest detected one)."""
    usable = [outcome for outcome in outcomes if _pair(outcome)]
    if not usable:
        return []
    latest = max(usable, key=lambda outcome: outcome.get("detectedAt") or "")
    return [outcome for outcome in usable if _pair(outcome) == _pair(latest)]


def _changes_vnr(outcome: dict) -> bool:
    return any("VNR" in field for field in outcome.get("changedFields") or [])


def release_info(source: dict, history: list[dict]) -> dict:
    """Checksum, release date and download time of one release of a change record.

    Only the checksum is taken from the change record, because records written by
    older app versions lack the other details; the rest comes from Source History.
    """
    checksum = source["checksum"].lower()
    stored = next((r for r in history if (r.get("checksum") or "").lower() == checksum), {})
    date = source.get("releaseDate")
    date = date.get("value") if isinstance(date, dict) else date
    return {
        "checksum": checksum,
        "releaseDate": stored.get("releaseDate") or date or checksum[:12],
        "retrievedAt": source.get("retrievedAt")
        or stored.get("firstRetrievedAt")
        or "2026-01-01T00:00:00+00:00",
    }


def choose_packages(pair: list[dict], changed_count: int = 3) -> tuple[list[dict], dict | None]:
    """Packages for one record each, and one more changed package for two records."""
    changed = [o for o in pair if o["changeKind"] == "FIELDS_CHANGED"]
    removed = [o for o in pair if o["changeKind"] == "NO_LONGER_PRESENT"]
    candidates = (
        [o for o in changed if _changes_vnr(o)][:1]
        + [o for o in changed if not _changes_vnr(o)][:changed_count]
        + removed[:1]
    )
    picked: list[dict] = []
    for outcome in candidates:
        if outcome["medicineIdentifier"] not in {p["medicineIdentifier"] for p in picked}:
            picked.append(outcome)
    used = {p["medicineIdentifier"] for p in picked}
    ambiguous = next((o for o in changed if o["medicineIdentifier"] not in used), None)
    return picked, ambiguous


def medicine_name(package_record: dict | None) -> str | None:
    """'Name strength, form' from a catalogue package record, or None if it has none."""
    product = (package_record or {}).get("product") or {}

    def value(field: str) -> str:
        item = product.get(field)
        text = item.get("value") if isinstance(item, dict) else item
        return " ".join(str(text or "").split())

    name, strength, form = value("name"), value("strength"), value("pharmaceuticalForm")
    if not name:
        return None
    label = f"{name} {strength}".strip()
    return f"{label}, {form}" if form else label


def _display(outcome: dict, names: dict[str, str]) -> str:
    package = outcome["medicineIdentifier"]
    name = names.get(package)
    if outcome["changeKind"] == "NO_LONGER_PRESENT":
        return f"{name} (no longer in the register)" if name else f"Package {package}"
    return name or f"Package {package}"


def fictional_records(
    picked: list[dict], ambiguous: dict | None, names: dict[str, str] | None = None
) -> dict:
    """The records file: one fictional record per picked package, two on ``ambiguous``.

    ``medicine_display`` is the medicine's name from the catalogue (``names``, by
    Pakkaustunnus) when known, otherwise the package number. The people are fictional.
    """
    names = names or {}
    records = []
    for number, outcome in enumerate(picked, start=1):
        records.append(
            {
                "record_id": f"SIM-DEMO-MED-{number}",
                "person_reference": f"SIM-DEMO-PERSON-{number}",
                "medicine_display": _display(outcome, names),
                "Pakkaustunnus": outcome["medicineIdentifier"],
            }
        )
    if ambiguous is not None:
        for suffix in "AB":
            records.append(
                {
                    "record_id": f"SIM-DEMO-MED-AMB-{suffix}",
                    "person_reference": f"SIM-DEMO-PERSON-AMB-{suffix}",
                    "medicine_display": _display(ambiguous, names),
                    "Pakkaustunnus": ambiguous["medicineIdentifier"],
                }
            )
    return {"dataset": DATASET, "records": records}


# --- running the backend ---------------------------------------------------------------


def _backend_env(data_dir: Path, database: str, records: Path | None) -> dict:
    env = dict(os.environ)
    env["DATABASE_URL"] = f"sqlite:///{data_dir.as_posix()}/{database}"
    env["SOURCE_RELEASE_STORAGE_DIR"] = f"{data_dir.as_posix()}/source-releases"
    env["DAILY_UPDATE_TIME"] = "off"
    if records is not None:
        env["SIMULATED_MEDICATION_RECORDS_PATH"] = records.as_posix()
    else:
        env.pop("SIMULATED_MEDICATION_RECORDS_PATH", None)
    return env


def _command(port: int) -> list[str]:
    return [sys.executable, "-m", "uvicorn", "backend.src.main:app", "--port", str(port)]


def start_backend(port: int, data_dir: Path, database: str, records: Path | None = None):
    process = subprocess.Popen(
        _command(port),
        cwd=ROOT,
        env=_backend_env(data_dir, database, records),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(90):
        time.sleep(1)
        if process.poll() is not None:
            break
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5)
            return process
        except OSError:
            pass
    process.kill()
    sys.exit(f"The backend did not start on port {port}. Is something else using that port?")


def stop_backend(process) -> None:
    process.terminate()
    try:
        process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        process.kill()


def get_json(port: int, path: str):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=600) as answer:
        return json.load(answer)


def check_fimea(port: int) -> None:
    """Feature 005's "Check for new Fimea release"; waits until it finishes."""
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/source-releases/latest-check", data=b"", method="POST"
    )
    try:
        urllib.request.urlopen(request, timeout=30)
    except urllib.error.HTTPError as error:
        if error.code != 409:  # 409: a check is already running
            raise
    status = {}
    for _ in range(600):
        time.sleep(2)
        status = get_json(port, "/api/source-releases/latest-check")
        if not status["running"]:
            break
    if status.get("error"):
        print(f"    Fimea check failed: {status['error']} (continuing with stored releases)")
    else:
        print(f"    Fimea check finished: {status.get('phase')}")


def serve(demo: Path) -> None:
    print("\nDemo backend running at http://127.0.0.1:8000; open the app as usual.")
    print("Press Ctrl+C to stop it.\n")
    try:
        subprocess.run(
            _command(8000),
            cwd=ROOT,
            env=_backend_env(demo, "demo.sqlite3", demo / "demo-records.json"),
            check=False,
        )
    except KeyboardInterrupt:
        pass


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def upload(curl: str, port: int, path: Path, release: dict, reference: Path, answer: Path):
    result = subprocess.run(
        [
            curl, "-s", "-S", "--max-time", "900", "-o", str(answer), "-w", "%{http_code}",
            "-X", "POST", f"http://127.0.0.1:{port}/api/source-releases/ingest",
            "-F", f"file=@{path}",
            "-F", "sourceName=Fimea Basic Register",
            "-F", f"sourceReleaseReference=<{reference}",
            "-F", f"retrievedAt={release['retrievedAt']}",
        ],
        capture_output=True,
        text=True,
        check=False,
    )  # fmt: skip
    if result.returncode != 0 or result.stdout != "200":
        sys.exit(f"Upload failed (HTTP {result.stdout}): {answer.read_text(encoding='utf-8')}")


# --- main -------------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--real", type=Path, default=Path("backend/data/real"))
    parser.add_argument("--demo", type=Path, default=Path("backend/data/demo-latest"))
    parser.add_argument("--port", type=int, default=8001, help="port of the helper backend")
    parser.add_argument("--changed", type=int, default=3, help="changed packages to pick")
    parser.add_argument("--rebuild", action="store_true", help="build the demo again")
    parser.add_argument("--offline", action="store_true", help="do not check Fimea")
    args = parser.parse_args()
    os.chdir(ROOT)  # the backend and the default paths are relative to the project

    demo = args.demo
    if args.offline and (demo / "demo.sqlite3").exists() and not args.rebuild:
        serve(demo)
        return
    if not (args.real / "real.sqlite3").exists():
        sys.exit(f"No real-data database in {args.real} (see README, 'Running with real data').")
    curl = shutil.which("curl.exe") or shutil.which("curl")
    if not curl:
        sys.exit("curl was not found.")

    print("1/3 Reading the newest real changes (with the Fimea check, a few minutes) ...")
    backend = start_backend(args.port, args.real, "real.sqlite3")
    try:
        if not args.offline:
            check_fimea(args.port)
        outcomes = get_json(args.port, "/api/change-processing-outcomes")
        history = get_json(args.port, "/api/source-history").get("basicRegister", [])
        picked, ambiguous = choose_packages(newest_pair(outcomes), args.changed)
        names = {}
        for outcome in [*picked, *([ambiguous] if ambiguous else [])]:
            package = outcome["medicineIdentifier"]
            try:
                record = get_json(args.port, f"/api/medicine-catalogue/packages/{quote(package)}")
            except (OSError, ValueError):  # e.g. 404: no longer in the catalogue
                continue
            if name := medicine_name(record):
                names[package] = name
    finally:
        stop_backend(backend)
    built = (demo / "demo.sqlite3").exists()
    if not outcomes:
        if built:
            serve(demo)
            return
        sys.exit("The real-data database has no compared release pair yet.")

    pair = newest_pair(outcomes)
    if not pair:
        sys.exit("No stored change records with source details; load a newer release first.")
    reference = next((o for o in pair if o["changeKind"] == "FIELDS_CHANGED"), pair[0])
    prior = release_info(reference["sources"]["prior"], history)
    current = release_info(reference["sources"]["current"], history)
    print(f"    Newest pair: {prior['releaseDate']} -> {current['releaseDate']}")
    built_from = f"{prior['checksum']} -> {current['checksum']}"
    marker = demo / "built-from.txt"
    if built and not args.rebuild and marker.exists() and marker.read_text() == built_from:
        print("    No new release since the demo was built; using the existing demo.")
        serve(demo)
        return

    print("2/3 Writing fictional records ...")
    if demo.exists():
        shutil.rmtree(demo)
    demo.mkdir(parents=True)
    records = fictional_records(picked, ambiguous, names)
    records_path = demo / "demo-records.json"
    records_path.write_text(json.dumps(records, indent=2), encoding="utf-8")
    for record in records["records"]:
        record_id, package = record["record_id"], record["Pakkaustunnus"]
        print(f"    {record_id:<22} {package:>8}  {record['medicine_display']}")

    print("3/3 Building the demo database (two uploads, up to a minute each) ...")
    files = {sha256(path): path for path in (args.real / "source-releases").rglob("*.xml")}
    for release in (prior, current):
        if release["checksum"] not in files:
            sys.exit(f"Stored file of release {release['releaseDate']} not found.")
    reference_path = demo / "release-reference.json"
    reference_path.write_text('{"value": "REAL-DEMO", "evidenceClass": "VERIFIED"}')
    backend = start_backend(args.port, demo, "demo.sqlite3", records_path)
    try:
        for release in (prior, current):
            print(f"    Loading {release['releaseDate']} ...")
            path = files[release["checksum"]]
            upload(curl, args.port, path, release, reference_path, demo / "upload-answer.json")
        cases = get_json(args.port, "/api/open-review-cases")
    finally:
        stop_backend(backend)
    marker.write_text(built_from)
    print(f"\nDone: {len(cases)} review cases in the demo database.")
    serve(demo)


if __name__ == "__main__":
    main()
