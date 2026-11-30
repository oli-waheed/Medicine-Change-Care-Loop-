r"""Package the real-data folder for sharing, without anything people typed.

Makes ``real-data.zip`` for the GitHub release ``real-data`` that the codespace
downloads (README, "Quick start in the browser"). The zip holds:

- the stored Fimea files (Basic Register releases and shortage lists, Fimea open
  data, CC BY 4.0), and
- a COPY of ``real.sqlite3`` with every table that holds people's input emptied:
  review cases and their status events (initials, notes), the hospital pharmacy
  settings (e-mail recipients), medicine interests, configuration changes and
  daily digests with their steps and deliveries.

Your own database is not changed. The digest outbox (``outbox/``, e-mails) and
other databases are left out. File paths stored on Windows are written with
forward slashes, so the copy works on Linux.

Usage, from the backend folder (the backend may keep running):

    python tools\package_real_data.py
"""

import argparse
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

PERSONAL_TABLES = (
    "case_status_events",
    "review_cases",
    "digest_deliveries",
    "digest_steps",
    "daily_digests",
    "configuration_changes",
    "medicine_interests",
    "hospital_pharmacy",
)
LEFT_OUT_FOLDERS = ("outbox",)
_WINDOWS_PATH = re.compile(r"(backend\\data\\.*)$")


def clean_database(database: Path) -> dict[str, int]:
    """Empty the personal tables and convert Windows paths. Returns rows removed per table."""
    removed: dict[str, int] = {}
    connection = sqlite3.connect(database)
    try:
        tables = {name for (name,) in connection.execute("SELECT name FROM sqlite_master")}
        for table in PERSONAL_TABLES:
            if table in tables:
                removed[table] = connection.execute(f'DELETE FROM "{table}"').rowcount
        for table in sorted(tables - set(PERSONAL_TABLES)):
            if table.startswith("sqlite_"):
                continue
            columns = [row[1] for row in connection.execute(f'PRAGMA table_info("{table}")')]
            for column in columns:
                rows = connection.execute(
                    f'SELECT rowid, "{column}" FROM "{table}"'
                    f" WHERE typeof(\"{column}\") = 'text' AND instr(\"{column}\", '\\') > 0"
                ).fetchall()
                for rowid, value in rows:
                    match = _WINDOWS_PATH.search(value)
                    if match and "\n" not in value:
                        connection.execute(
                            f'UPDATE "{table}" SET "{column}" = ? WHERE rowid = ?',
                            (match.group(1).replace("\\", "/"), rowid),
                        )
        connection.commit()
        connection.execute("VACUUM")
    finally:
        connection.close()
    return removed


def package(real: Path, out: Path) -> dict[str, int]:
    """Write the zip; returns rows removed per personal table."""
    database = real / "real.sqlite3"
    if not database.exists():
        raise FileNotFoundError(f"No real-data database: {database}")
    with tempfile.TemporaryDirectory() as temporary:
        copy = Path(temporary) / "real.sqlite3"
        source = sqlite3.connect(database)
        target = sqlite3.connect(copy)
        try:
            source.backup(target)  # a consistent copy, also while the backend runs
        finally:
            target.close()
            source.close()
        removed = clean_database(copy)
        out.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write(copy, "real/real.sqlite3")
            for path in sorted(real.rglob("*")):
                relative = path.relative_to(real)
                if not path.is_file() or relative.parts[0] in LEFT_OUT_FOLDERS:
                    continue
                if path.name.startswith("real.sqlite3") or path.suffix == ".sqlite3":
                    continue
                archive.write(path, "real/" + relative.as_posix())
    return removed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--real", type=Path, default=ROOT / "backend" / "data" / "real")
    parser.add_argument("--out", type=Path, default=ROOT / "backend" / "data" / "real-data.zip")
    args = parser.parse_args()
    try:
        removed = package(args.real, args.out)
    except FileNotFoundError as error:
        sys.exit(str(error))
    print("Left out of the copy (rows):")
    for table, count in removed.items():
        print(f"    {table:<24} {count}")
    print("Also left out: the digest outbox (e-mails).")
    size = args.out.stat().st_size / 1_000_000
    print(f"\nReady: {args.out.resolve()} ({size:.0f} MB)")
    print("Upload it to the GitHub release 'real-data' (README, 'Quick start in the browser').")
    if os.name == "nt":  # show the file in Explorer, ready to drag into the release
        subprocess.run(["explorer", "/select,", str(args.out.resolve())], check=False)


if __name__ == "__main__":
    main()
