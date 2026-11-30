"""Feature 018: the demo-data tool builds the guided demo from simulated fixtures only."""

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

TOOL = Path(__file__).parents[3] / "backend" / "tools" / "demo_data.py"


def test_demo_data_builds_the_guided_demo(tmp_path):
    out = tmp_path / "demo"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("FIMEA_", "DATABASE_URL"))}
    result = subprocess.run(
        [sys.executable, str(TOOL), "--out", str(out)],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
        check=True,
    )
    summary = json.loads(result.stdout.split("\n", 1)[1])
    assert summary["openCases"] == 2 and summary["shortages"] == 2
    assert summary["digest"]["sourceStatus"] == "CURRENT"
    assert summary["digest"]["counts"]["CHANGED"] == 2
    assert summary["digest"]["deliveries"] == ["SENT"]
    assert len(list((out / "outbox").glob("*.eml"))) == 1

    # Only simulated records reach the demo database.
    with sqlite3.connect(out / "demo.sqlite3") as db:
        records = [row[0] for row in db.execute("select record_id from review_cases")]
    assert records and all(value.startswith("SIM-") for value in records)

    again = subprocess.run(
        [sys.executable, str(TOOL), "--out", str(out)], capture_output=True, text=True, env=env
    )
    assert again.returncode != 0 and "--force" in again.stderr
