"""backend/tools/package_real_data.py: the shared zip holds no people's input."""

import importlib.util
import sqlite3
import zipfile
from pathlib import Path

from sqlalchemy import create_engine

from src.models import Base

ROOT = Path(__file__).parents[2]
spec = importlib.util.spec_from_file_location(
    "package_real_data", ROOT / "backend" / "tools" / "package_real_data.py"
)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


def _real_folder(tmp_path: Path) -> Path:
    real = tmp_path / "real"
    (real / "source-releases" / "sha256-abc").mkdir(parents=True)
    (real / "source-releases" / "sha256-abc" / "Perusrekisteri.xml").write_text("<x/>")
    (real / "shortages").mkdir()
    (real / "shortages" / "Shortages.txt").write_text("a;b")
    (real / "outbox").mkdir()
    (real / "outbox" / "digest.eml").write_text("To: someone@example.com")
    database = real / "real.sqlite3"
    Base.metadata.create_all(create_engine(f"sqlite:///{database}"))
    connection = sqlite3.connect(database)
    for table in tool.PERSONAL_TABLES:
        columns = [row for row in connection.execute(f'PRAGMA table_info("{table}")')]
        values = []
        for _, name, kind, *_ in columns:
            values.append(1 if "INT" in kind.upper() or "BOOL" in kind.upper() else f"AB {name}")
        marks = ", ".join("?" for _ in columns)
        connection.execute(f'INSERT INTO "{table}" VALUES ({marks})', values)
    connection.execute("CREATE TABLE paths (location TEXT)")
    connection.execute(
        "INSERT INTO paths VALUES (?)", ("backend\\data\\real\\source-releases\\sha256-abc",)
    )
    connection.commit()
    connection.close()
    return real


def test_zip_has_fimea_files_and_a_cleaned_database_copy(tmp_path):
    real = _real_folder(tmp_path)
    out = tmp_path / "real-data.zip"

    removed = tool.package(real, out)

    assert set(removed) == set(tool.PERSONAL_TABLES)
    assert all(count == 1 for count in removed.values())
    with zipfile.ZipFile(out) as archive:
        names = set(archive.namelist())
        archive.extract("real/real.sqlite3", tmp_path / "unpacked")
    assert names == {
        "real/real.sqlite3",
        "real/source-releases/sha256-abc/Perusrekisteri.xml",
        "real/shortages/Shortages.txt",
    }
    copy = sqlite3.connect(tmp_path / "unpacked" / "real" / "real.sqlite3")
    for table in tool.PERSONAL_TABLES:
        assert copy.execute(f'SELECT count(*) FROM "{table}"').fetchone() == (0,)
    assert copy.execute("SELECT location FROM paths").fetchone() == (
        "backend/data/real/source-releases/sha256-abc",
    )
    copy.close()


def test_own_database_is_not_changed(tmp_path):
    real = _real_folder(tmp_path)
    tool.package(real, tmp_path / "real-data.zip")
    own = sqlite3.connect(real / "real.sqlite3")
    for table in tool.PERSONAL_TABLES:
        assert own.execute(f'SELECT count(*) FROM "{table}"').fetchone() == (1,)
    own.close()
