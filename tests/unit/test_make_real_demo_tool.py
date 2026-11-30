"""The demo helper backend/tools/make_real_demo.py: package choice and fictional records."""

import importlib.util
from pathlib import Path

from src.services.simulated_medication_records import load_simulated_medication_records

ROOT = Path(__file__).parents[2]
spec = importlib.util.spec_from_file_location(
    "make_real_demo", ROOT / "backend" / "tools" / "make_real_demo.py"
)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


def _outcome(package: str, kind: str = "FIELDS_CHANGED", fields=(), order: int = 2) -> dict:
    return {
        "medicineIdentifier": package,
        "changeKind": kind,
        "changedFields": list(fields),
        "sources": {"prior": {"checksum": f"r{order - 1}"}, "current": {"checksum": f"r{order}"}},
        "sourceOrder": {"prior": order - 1, "current": order},
        "detectedAt": f"2026-11-{order:02d}T10:00:00+00:00",
    }


def test_only_the_newest_pair_is_used():
    outcomes = [_outcome("OLD", order=2), _outcome("NEW-1", order=3), _outcome("NEW-2", order=3)]
    assert [o["medicineIdentifier"] for o in tool.newest_pair(outcomes)] == ["NEW-1", "NEW-2"]


def test_shortage_changes_are_not_a_release_pair():
    shortage_source = {"sourceName": "Fimea shortage data (Shortages.txt)", "checksum": "s"}
    shortage = {
        "medicineIdentifier": "VNR-1",
        "changeKind": "FIELDS_CHANGED",
        "sources": {"prior": shortage_source, "current": dict(shortage_source, checksum="t")},
        "detectedAt": "2026-12-31T00:00:00+00:00",
    }
    outcomes = [_outcome("NEW-1", order=3), shortage]
    assert [o["medicineIdentifier"] for o in tool.newest_pair(outcomes)] == ["NEW-1"]


def test_release_details_come_from_source_history_when_missing():
    history = [
        {"checksum": "ABC", "releaseDate": "2026-11-30", "firstRetrievedAt": "2026-11-30T01:00"}
    ]
    info = tool.release_info({"checksum": "abc"}, history)
    assert info == {
        "checksum": "abc",
        "releaseDate": "2026-11-30",
        "retrievedAt": "2026-11-30T01:00",
    }


def test_outcomes_written_by_older_versions_are_skipped():
    old = {"medicineIdentifier": "OLD", "changeKind": "FIELDS_CHANGED", "detectedAt": "2026-12-01"}
    outcomes = [old, _outcome("NEW-1", order=3)]
    assert [o["medicineIdentifier"] for o in tool.newest_pair(outcomes)] == ["NEW-1"]
    assert tool.newest_pair([old]) == []


def test_choice_covers_vnr_other_changes_removal_and_an_ambiguous_package():
    pair = [
        _outcome("P1", fields=["Pakkaus/Pakkauskokoteksti"]),
        _outcome("P2", fields=["Pakkaus/VNR-numero"]),
        _outcome("P3", fields=["Laakevalmiste/Kauppanimi"]),
        _outcome("P4", fields=["Pakkaus/JulkinenTarkenne"]),
        _outcome("P5", fields=["Pakkaus/Pakkauskokoteksti"]),
        _outcome("P6", fields=["Pakkaus/Pakkauskokoteksti"]),
        _outcome("R1", kind="NO_LONGER_PRESENT"),
        _outcome("R2", kind="NO_LONGER_PRESENT"),
    ]
    picked, ambiguous = tool.choose_packages(pair, changed_count=3)
    assert [o["medicineIdentifier"] for o in picked] == ["P2", "P1", "P3", "P4", "R1"]
    assert ambiguous["medicineIdentifier"] == "P5"


def test_small_pairs_give_what_they_have():
    picked, ambiguous = tool.choose_packages([_outcome("ONLY")])
    assert [o["medicineIdentifier"] for o in picked] == ["ONLY"]
    assert ambiguous is None
    assert tool.choose_packages([]) == ([], None)


def test_records_are_fictional_and_load_as_simulated(tmp_path):
    picked = [_outcome("P1"), _outcome("R1", kind="NO_LONGER_PRESENT")]
    data = tool.fictional_records(picked, _outcome("P5"))
    assert data["dataset"].startswith("SIMULATED")
    for record in data["records"]:
        assert record["record_id"].startswith("SIM-DEMO-MED-")
        assert record["person_reference"].startswith("SIM-DEMO-PERSON-")
    assert [r["Pakkaustunnus"] for r in data["records"]] == ["P1", "R1", "P5", "P5"]

    path = tmp_path / "records.json"
    path.write_text(tool.json.dumps(data), encoding="utf-8")
    loaded = load_simulated_medication_records(path)
    assert len(loaded) == 4


def _catalogue(name, strength="", form=""):
    return {
        "product": {
            "name": {"state": "value", "value": name},
            "strength": {"state": "value", "value": strength},
            "pharmaceuticalForm": {"state": "value", "value": form},
        }
    }


def test_medicine_name_from_the_catalogue_record():
    assert tool.medicine_name(_catalogue("Panadol", "500 mg", "tabletti")) == (
        "Panadol 500 mg, tabletti"
    )
    assert tool.medicine_name(_catalogue("Panadol")) == "Panadol"
    assert tool.medicine_name(_catalogue("")) is None
    assert tool.medicine_name(None) is None


def test_records_are_labelled_with_the_medicine_name():
    picked = [_outcome("P1"), _outcome("R1", kind="NO_LONGER_PRESENT"), _outcome("P2")]
    names = {"P1": "Panadol 500 mg, tabletti", "R1": "Burana 400 mg, tabletti"}
    displays = [
        r["medicine_display"] for r in tool.fictional_records(picked, None, names)["records"]
    ]
    assert displays == [
        "Panadol 500 mg, tabletti",
        "Burana 400 mg, tabletti (no longer in the register)",
        "Package P2",
    ]
