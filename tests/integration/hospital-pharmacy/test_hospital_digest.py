"""Feature 019: the simulated hospital pharmacy's daily digest.

The synthetic links release and synthetic shortage files (written by the test)
go through the real ingestion and update; digests, deliveries to a local outbox
and steps are the real code.
"""

import email
import json
import re
from datetime import UTC, datetime, timedelta
from email import policy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.services.medicine_shortages import update_shortages
from src.services.notifications import NotificationError
from src.workflows.hospital_digest import generate_and_deliver

ROOT = Path(__file__).parents[3]
RELEASES = ROOT / "tests" / "fixtures" / "fimea-basic-register"
API = "/api/hospital-pharmacy"
HEADER = (
    '"NordicArticleNumber";"Valid";"UnavailableFrom";"EndingDate";'
    '"DateOfTheNotification";"Updated";"Company"'
)
CLINICAL = re.compile(
    r"\b(urgen\w*|priorit\w*|severity|risk\w*|recommend\w*|diagnos\w*|substitut\w*|"
    r"treatment|dos(e|es|ing|age)|contraindicat\w*|interaction\w*|should|alternative\w*|"
    r"preferred)\b",
    re.IGNORECASE,
)
FIRST = [
    ("SIM-VNR-200", "K", "2099-01-01", "2099-02-15"),
    ("SIM-VNR-L12", "K", "2099-01-02", "2099-01-20"),
]
SECOND = [
    ("SIM-VNR-200", "K", "2099-01-01", "2099-03-31"),
    ("SIM-VNR-L31", "K", "2099-01-05", "2099-02-01"),
]
EXAMPLE = "Fictional group (test): ATC Z01"
DAY1 = datetime(2099, 1, 5, 5, 0, tzinfo=UTC)
DAY2 = datetime(2099, 1, 6, 5, 0, tzinfo=UTC)


def _file(rows) -> bytes:
    lines = [HEADER] + [
        f'"{vnr}";"{valid}";"{start}";"{end}";"2098-12-01";"2099-01-04";"Fictional Pharma Oy"'
        for vnr, valid, start, end in rows
    ]
    return ("\r\n".join(lines) + "\r\n").encode()


def _download(app, rows, when):
    def download(url, max_bytes, target):
        data = _file(rows)
        target.write(data)
        return len(data)

    update_shortages(
        store=app.state.store,
        config=app.state.source_release_config,
        download=download,
        now=lambda: when,
    )


@pytest.fixture
def app(isolated_app):
    for name in (
        "shortage_reader",
        "link_index_cache",
        "stored_shortage_files",
        "notification_provider",
    ):
        setattr(isolated_app.state, name, None)
    return isolated_app


@pytest.fixture
def client(app):
    with TestClient(app) as client:
        response = client.post(
            "/api/source-releases/ingest",
            files={
                "file": (
                    "Perusrekisteri.xml",
                    (RELEASES / "links-release.xml").read_bytes(),
                    "application/xml",
                )
            },
            data={
                "sourceName": "Fimea Basic Register",
                "sourceReleaseReference": json.dumps(
                    {"value": "links", "evidenceClass": "VERIFIED"}
                ),
                "retrievedAt": "2099-01-04T06:00:00+00:00",
            },
        )
        assert response.status_code == 200, response.text
        # The synthetic release uses fictional ATC-style codes (Z is not a real
        # ATC main group), so the seeded examples do not match it.
        added = client.post(
            f"{API}/interests",
            json={"kind": "ATC_PREFIX", "value": "Z01", "label": EXAMPLE, "initials": "TS"},
        )
        assert added.status_code == 201, added.text
        _download(app, FIRST, DAY1)
        _download(app, SECOND, DAY2)
        yield client


def _outbox(app) -> list[Path]:
    folder = app.state.source_release_config.digest_outbox_dir
    return sorted(folder.glob("*.eml")) if folder.exists() else []


def test_simulated_pharmacy_and_example_interests(client):
    body = client.get(API).json()
    assert body["pharmacy"]["name"] == "Simulated Hospital Pharmacy"
    assert body["pharmacy"]["recipients"] == ["pharmacy@sim-hospital.example.invalid"]
    assert [(i["kind"], i["value"], i["createdBy"]) for i in body["interests"]] == [
        ("ATC_PREFIX", "C01", "SYSTEM"),
        ("ATC_PREFIX", "L01", "SYSTEM"),
        ("ATC_PREFIX", "N01", "SYSTEM"),
        ("ATC_PREFIX", "Z01", "TS"),
    ]
    assert "local outbox" in body["notice"]


def test_digest_sorts_new_changed_and_ended_with_same_substance_products(client, app):
    result = generate_and_deliver(app, trigger="TEST", now=DAY2 + timedelta(hours=1))
    assert result["created"] is True and result["sourceStatus"] == "CURRENT"
    assert result["counts"] == {"NEW": 1, "CHANGED": 1, "ENDED": 1, "ONGOING": 0, "LISTED": 0}
    digest = client.get(f"{API}/digests/{result['digestId']}").json()
    items = {item["vnr"]: item for item in digest["items"]}
    assert [item["kind"] for item in digest["items"]] == ["NEW", "CHANGED", "ENDED"]

    changed = items["SIM-VNR-200"]
    assert changed["changedColumns"] == ["EndingDate"]
    assert changed["previousRow"]["endingDate"] == "2099-02-15"
    assert changed["row"]["endingDate"] == "2099-03-31"
    assert changed["uncertain"] == [
        "This VNR belongs to 2 product records; check which one the hospital uses."
    ]
    assert [i["value"] for i in changed["matchedInterests"]] == ["Z01"]

    ended = items["SIM-VNR-L12"]
    assert ended["row"] is None and ended["previousRow"]["vnr"] == "SIM-VNR-L12"
    same = ended["sameSubstance"]
    assert same["certainty"] == "VERIFIED" and same["total"] == 1
    (other,) = same["items"]
    assert other["productReference"] == "SYN-PROD-L2"
    assert (other["sameStrength"], other["sameForm"]) == (False, True)

    new = items["SIM-VNR-L31"]
    assert new["kind"] == "NEW" and new["sameSubstance"]["total"] == 0
    text = json.dumps(digest)
    assert not CLINICAL.search(text)
    assert "not shown to be available" in digest["notice"]


def test_only_monitored_medicines_are_listed(client, app):
    hospital = client.get(API).json()
    for interest in hospital["interests"]:
        client.delete(f"{API}/interests/{interest['interestId']}", params={"initials": "AB"})
    client.post(
        f"{API}/interests",
        json={"kind": "VNR", "value": "SIM-VNR-L31", "label": "Single VNR", "initials": "AB"},
    )
    result = generate_and_deliver(app, trigger="TEST", now=DAY2)
    digest = client.get(f"{API}/digests/{result['digestId']}").json()
    assert [item["vnr"] for item in digest["items"]] == ["SIM-VNR-L31"]
    by_code = client.post(
        f"{API}/interests",
        json={
            "kind": "SUBSTANCE_CODE",
            "value": "SIM-SL02",
            "label": "Other substance",
            "initials": "AB",
        },
    )
    assert by_code.status_code == 201


def test_e_mail_goes_to_the_outbox_once(client, app):
    first = generate_and_deliver(app, trigger="TEST", now=DAY2)
    again = generate_and_deliver(app, trigger="TEST", now=DAY2)
    assert first["digestId"] == again["digestId"] and again["created"] is False
    assert [d["status"] for d in first["deliveries"]] == ["SENT"]
    assert again["deliveries"] == []
    (path,) = _outbox(app)
    message = email.message_from_bytes(path.read_bytes(), policy=policy.default)
    assert message["To"] == "pharmacy@sim-hospital.example.invalid"
    assert message["Subject"] == (
        "Daily medicine availability digest - Simulated Hospital Pharmacy - 2099-01-06"
    )
    body = message.get_content()
    assert "New shortage reports (1)" in body and "Changed shortage reports (1)" in body
    assert "catalogue links only" in body
    assert "Finnish Medicines Agency Fimea, CC BY 4.0" in body
    assert f"/hospital-pharmacy?digest={first['digestId']}" in body
    assert not CLINICAL.search(body)
    deliveries = client.get(f"{API}/deliveries").json()["deliveries"]
    assert [(d["status"], d["attempts"]) for d in deliveries] == [("SENT", 1)]


def test_failed_delivery_is_recorded_and_retried(client, app):
    class Flaky:
        calls = 0

        def send(self, recipient, subject, body):
            Flaky.calls += 1
            if Flaky.calls == 1:
                raise NotificationError("outbox temporarily unavailable")
            return "sent"

    app.state.notification_provider = Flaky()
    first = generate_and_deliver(app, trigger="TEST", now=DAY2)
    assert first["deliveries"] == [
        {"recipient": "pharmacy@sim-hospital.example.invalid", "status": "FAILED", "attempts": 1}
    ]
    second = generate_and_deliver(app, trigger="TEST", now=DAY2)
    assert second["deliveries"][0]["status"] == "SENT"
    assert second["deliveries"][0]["attempts"] == 2
    assert generate_and_deliver(app, trigger="TEST", now=DAY2)["deliveries"] == []


def test_a_stale_source_is_said_plainly(client, app):
    result = generate_and_deliver(app, trigger="TEST", now=DAY2 + timedelta(days=2))
    assert result["sourceStatus"] == "NOT_CURRENT"
    digest = client.get(f"{API}/digests/{result['digestId']}").json()
    assert "more than 36 hours ago" in digest["sourceProblems"][0]
    (path,) = _outbox(app)
    assert email.message_from_bytes(path.read_bytes(), policy=policy.default)["Subject"].endswith(
        "- SOURCE NOT CURRENT"
    )


def test_settings_accept_only_simulated_addresses(client, app):
    real = client.put(
        API,
        json={
            "name": "Ward",
            "recipients": ["someone@hospital.fi"],
            "enabled": True,
            "initials": "AB",
        },
    )
    assert real.status_code == 422 and "simulated" in real.json()["detail"]["message"]
    ok = client.put(
        API,
        json={
            "name": "Simulated Central Hospital Pharmacy",
            "recipients": ["a@sim.example.invalid", "b@example.org"],
            "enabled": False,
            "initials": "ab",
        },
    )
    assert ok.status_code == 200
    changes = ok.json()["configurationChanges"]
    assert changes[0]["action"] == "SETTINGS_CHANGED" and changes[0]["initials"] == "AB"
    # Disabled: the digest is still made for the dashboard, but nothing is sent.
    result = generate_and_deliver(app, trigger="TEST", now=DAY2)
    assert result["deliveries"] == [] and _outbox(app) == []


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ({"kind": "ATC_PREFIX", "value": "cardio", "label": "x"}, "ATC prefix"),
        ({"kind": "ATC_PREFIX", "value": "C01", "label": "dup"}, "already exists"),
        ({"kind": "VNR", "value": "SIM VNR", "label": "x"}, "VNR"),
        ({"kind": "VNR", "value": "SIM-VNR-1", "label": ""}, "label"),
    ],
)
def test_interest_rules(client, body, message):
    response = client.post(f"{API}/interests", json={**body, "initials": "AB"})
    assert response.status_code == 422 and message in response.json()["detail"]["message"]
    no_initials = client.post(f"{API}/interests", json={**body, "initials": "1"})
    assert no_initials.status_code == 422


def test_review_and_communication_steps(client, app):
    result = generate_and_deliver(app, trigger="TEST", now=DAY2)
    digest = client.get(f"{API}/digests/{result['digestId']}").json()
    item = digest["items"][0]["itemId"]
    url = f"{API}/digests/{result['digestId']}/items/{item}/steps"
    assert client.post(url, json={"step": "REVIEWED", "initials": "AB"}).status_code == 201
    missing_department = client.post(url, json={"step": "COMMUNICATED", "initials": "AB"})
    assert missing_department.status_code == 422
    told = client.post(
        url,
        json={
            "step": "COMMUNICATED",
            "initials": "CD",
            "department": "Cardiology ward 3",
            "note": "Told the ward pharmacist.",
        },
    )
    assert told.status_code == 201
    assert (
        client.post(url, json={"step": "NO_COMMUNICATION_NEEDED", "initials": "AB"}).status_code
        == 422
    )
    unknown = client.post(
        f"{API}/digests/{result['digestId']}/items/NONE/steps",
        json={"step": "REVIEWED", "initials": "AB"},
    )
    assert unknown.status_code == 404
    steps = client.get(f"{API}/digests/{result['digestId']}").json()["steps"]
    assert [(s["step"], s["initials"], s["department"]) for s in steps] == [
        ("REVIEWED", "AB", None),
        ("COMMUNICATED", "CD", "Cardiology ward 3"),
    ]
    # Steps never touch review cases.
    assert client.get("/api/open-review-cases").json() == []


def test_the_button_and_history(client, app):
    response = client.post(f"{API}/digests/generate")
    assert response.status_code == 200
    listed = client.get(f"{API}/digests").json()["digests"]
    assert listed[0]["digestId"] == response.json()["digestId"]
    assert listed[0]["trigger"] == "BUTTON"
    assert client.get(f"{API}/digests/NONE").status_code == 404


def test_without_sources_the_digest_says_why(app):
    with TestClient(app) as client:
        result = client.post(f"{API}/digests/generate").json()
        assert result["sourceStatus"] == "NOT_CURRENT"
        digest = client.get(f"{API}/digests/{result['digestId']}").json()
        assert digest["items"] == []
        assert "No shortage file has been downloaded." in digest["sourceProblems"]
