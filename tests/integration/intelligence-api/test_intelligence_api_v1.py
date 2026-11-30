"""Feature 017: the read-only medicine intelligence API (version 1).

Synthetic releases and shortage file through the real ingestion and update.
"""

import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.services.medicine_shortages import update_shortages

ROOT = Path(__file__).parents[3]
RELEASES = ROOT / "tests" / "fixtures" / "fimea-basic-register"
SHORTAGES = ROOT / "tests" / "fixtures" / "fimea-shortages"
API = "/api/v1"


def _upload(client, name: str, day: int) -> None:
    response = client.post(
        "/api/source-releases/ingest",
        files={"file": ("Perusrekisteri.xml", (RELEASES / name).read_bytes(), "application/xml")},
        data={
            "sourceName": "Fimea Basic Register",
            "sourceReleaseReference": json.dumps({"value": name, "evidenceClass": "VERIFIED"}),
            "retrievedAt": f"2099-01-{day:02d}T06:00:00+00:00",
        },
    )
    assert response.status_code == 200, response.text


def _shortages(app) -> None:
    def download(url, max_bytes, target):
        data = (SHORTAGES / "shortages.txt").read_bytes()
        target.write(data)
        return len(data)

    update_shortages(
        store=app.state.store,
        config=app.state.source_release_config,
        download=download,
        now=lambda: datetime(2099, 1, 5, 5, 0, tzinfo=UTC),
    )


@pytest.fixture
def app(isolated_app):
    for name in ("shortage_reader", "link_index_cache", "stored_shortage_files"):
        setattr(isolated_app.state, name, None)
    return isolated_app


@pytest.fixture
def client(app):
    with TestClient(app) as client:
        _upload(client, "prior-release.xml", 3)
        _upload(client, "current-release.xml", 4)
        _shortages(app)
        yield client


def _envelope(response) -> dict:
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["apiVersion"] == "1.0"
    assert body["licence"] == "CC BY 4.0"
    assert "Fimea" in body["attribution"]
    assert "No patient data" in body["notice"]
    return body


def test_index_names_sources_and_endpoints(client):
    body = _envelope(client.get(API))
    assert body["source"]["catalogueRelease"]["releaseDate"] == "2099-01-02"
    assert body["source"]["shortageFile"]["captureReference"].startswith("sha256-")
    assert body["data"]["authentication"] == "none (prototype)"
    assert "GET /api/v1/vnr/{vnr}" in body["data"]["endpoints"]


def test_dispensing_time_check_by_vnr(client):
    data = _envelope(client.get(f"{API}/vnr/SIM-VNR-200"))["data"]
    assert [p["pakkaustunnus"] for p in data["packages"]] == ["SIM-PKG-200"]
    assert data["shortageStatus"] == "LISTED"
    (row,) = data["shortageRows"]
    assert (row["valid"], row["unavailableFrom"]) == ("K", "2099-01-01")
    assert data["recentChanges"] == []  # SIM-PKG-200 did not change
    changed = _envelope(client.get(f"{API}/vnr/SIM-VNR-500"))["data"]
    assert [c["currentReleaseDate"] for c in changed["recentChanges"]] == ["2099-01-02"]
    assert changed["shortageRows"][0]["valid"] == "E"


def test_a_vnr_only_in_the_shortage_file_and_an_unknown_vnr(client):
    data = _envelope(client.get(f"{API}/vnr/SIM-VNR-900"))["data"]
    assert data["packages"] == [] and data["shortageStatus"] == "LISTED"
    missing = client.get(f"{API}/vnr/SIM-VNR-UNKNOWN")
    assert missing.status_code == 404
    assert missing.json()["detail"]["code"] == "VNR_NOT_FOUND"


def test_package_with_changes_supply_and_links(client):
    data = _envelope(client.get(f"{API}/packages/SIM-PKG-100"))["data"]
    assert data["package"]["vnr"]["value"] == "SIM-VNR-100"
    assert data["recentChanges"][0]["kind"] == "FIELDS_CHANGED"
    assert "Laakevalmiste/Kauppanimi" in data["recentChanges"][0]["changedFields"]
    assert data["supply"]["status"] == "NOT_LISTED"
    assert {link["id"] for link in data["links"]} >= {"SAME_PRODUCT", "SAME_VNR", "SHORTAGES"}
    assert client.get(f"{API}/packages/SIM-PKG-NONE").status_code == 404


def test_changes_are_paged_and_filtered(client):
    data = _envelope(client.get(f"{API}/changes", params={"pageSize": 2}))["data"]
    assert data["total"] == 4  # 100 and 500 changed, 300 removed, 400 new
    assert len(data["items"]) == 2 and data["page"] == 1
    removed = _envelope(client.get(f"{API}/changes", params={"kind": "NO_LONGER_PRESENT"}))
    assert [i["pakkaustunnus"] for i in removed["data"]["items"]] == ["SIM-PKG-300"]
    later = _envelope(client.get(f"{API}/changes", params={"since": "2099-01-03"}))
    assert later["data"]["total"] == 0
    assert client.get(f"{API}/changes", params={"since": "yesterday"}).status_code == 422
    assert client.get(f"{API}/changes", params={"kind": "OTHER"}).status_code == 422
    assert client.get(f"{API}/changes", params={"pageSize": 1000}).status_code == 422


def test_shortages_and_quality_checks(client):
    data = _envelope(client.get(f"{API}/shortages", params={"valid": "K"}))["data"]
    assert [(r["vnr"], r["packages"]) for r in data["items"]] == [
        ("SIM-VNR-200", ["SIM-PKG-200"]),
        ("SIM-VNR-900", []),
    ]
    checks = _envelope(client.get(f"{API}/quality-checks"))["data"]["items"]
    assert len(checks) == 1 and checks[0]["currentReleaseDate"] == "2099-01-02"


def test_an_api_key_is_required_when_configured(client, app):
    app.state.source_release_config = replace(app.state.source_release_config, api_key="sim-key")
    assert client.get(API).status_code == 401
    assert client.get(API, headers={"X-API-Key": "wrong"}).status_code == 401
    body = _envelope(client.get(API, headers={"X-API-Key": "sim-key"}))
    assert body["data"]["authentication"] == "apiKey (X-API-Key)"
    # The rest of the app is not affected.
    assert client.get("/api/open-review-cases").status_code == 200


def test_without_a_catalogue_release(app):
    with TestClient(app) as client:
        assert client.get(f"{API}/vnr/SIM-VNR-200").status_code == 503
        assert client.get(f"{API}/shortages").status_code == 503
        assert _envelope(client.get(API))["source"]["catalogueRelease"] is None
