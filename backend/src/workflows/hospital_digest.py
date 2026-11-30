"""Feature 019: generate the daily digest and deliver it, once per recipient.

Run by the daily update after its downloads, and by the dashboard's button.
The same sources, interests and date give the same digest, stored once; each
recipient gets it at most once. Failed deliveries are retried on later runs, up
to ``MAX_ATTEMPTS`` times. A digest made from a source that is not current says
so in its status and in the e-mail subject.
"""

import logging
from datetime import UTC, datetime

from fastapi import FastAPI

from ..services.hospital_digest import build_digest, digest_email
from ..services.hospital_store import HospitalPharmacyStore
from ..services.medicine_links import LinkIndexCache
from ..services.medicine_shortages import ShortageFile
from ..services.notifications import LocalOutboxProvider, NotificationError
from ..services.shortage_review_cases import read_capture

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 3
RETRY_DIGESTS = 7


def _shortage_files(app: FastAPI):
    """The active shortage file and the one downloaded before it (different content)."""
    timeline = app.state.store.shortage_timeline()
    if not timeline:
        return None, None
    active_capture = timeline[-1][1]
    previous_capture = next(
        (c for _, c in reversed(timeline) if c.checksum != active_capture.checksum), None
    )

    def load(capture):
        if capture is None:
            return None
        try:
            return ShortageFile(capture, read_capture(capture))
        except (OSError, ValueError):
            logger.exception("Stored shortage file %s could not be read.", capture.checksum)
            return None

    return load(active_capture), load(previous_capture)


def _catalogue(app: FastAPI):
    from ..api.medicine_catalogue import catalogue_service

    try:
        baseline = catalogue_service(app).get_baseline()
    except (ValueError, OSError):
        return None, None
    if baseline is None:
        return None, None
    cache = getattr(app.state, "link_index_cache", None)
    if cache is None:
        cache = app.state.link_index_cache = LinkIndexCache()
    return cache.get(baseline.release_id, baseline.snapshots), {
        "releaseId": baseline.release_id,
        "releaseDate": baseline.capture.source_order_value,
    }


def provider(app: FastAPI):
    custom = getattr(app.state, "notification_provider", None)
    return custom or LocalOutboxProvider(app.state.source_release_config.digest_outbox_dir)


def deliver(app: FastAPI, digest: dict) -> list[dict]:
    """Send a stored digest to its recipients; skips sent ones and exhausted retries."""
    hospital = HospitalPharmacyStore(app.state.store)
    pharmacy = hospital.pharmacy()
    results = []
    if not pharmacy.enabled:
        return results
    sender = provider(app)
    link = (
        f"{app.state.source_release_config.app_base_url.rstrip('/')}"
        f"/hospital-pharmacy?digest={digest['digestId']}"
    )
    subject, body = digest_email(digest, digest["pharmacyName"], link)
    for recipient in digest["recipients"]:
        existing = hospital.delivery(digest["digestId"], recipient)
        if existing is not None and (
            existing.status == "SENT" or existing.attempts >= MAX_ATTEMPTS
        ):
            continue
        try:
            reference = sender.send(recipient, subject, body)
        except NotificationError as error:
            row = hospital.record_attempt(
                digest_id=digest["digestId"],
                recipient=recipient,
                ok=False,
                error=str(error),
                outbox_file=None,
            )
        else:
            row = hospital.record_attempt(
                digest_id=digest["digestId"],
                recipient=recipient,
                ok=True,
                error=None,
                outbox_file=reference,
            )
        results.append({"recipient": recipient, "status": row.status, "attempts": row.attempts})
    return results


def generate_and_deliver(app: FastAPI, trigger: str, now: datetime | None = None) -> dict:
    """Make today's digest (once) and deliver it; then retry recent failed deliveries."""
    now = now or datetime.now(UTC)
    hospital = HospitalPharmacyStore(app.state.store)
    pharmacy = hospital.pharmacy()
    index, release = _catalogue(app)
    active, previous = _shortage_files(app)
    payload = build_digest(
        digest_date=now.date().isoformat(),
        interests=hospital.interests(),
        index=index,
        release=release,
        active=active,
        previous=previous,
        now=now,
    )
    payload["pharmacyName"] = pharmacy.name
    payload["recipients"] = list(pharmacy.recipients) if pharmacy.enabled else []
    created = hospital.record_digest(payload, trigger)
    digest = hospital.digest(payload["digestId"])
    deliveries = deliver(app, digest)
    for summary in hospital.digests(limit=RETRY_DIGESTS):
        if summary["digestId"] != digest["digestId"]:
            deliveries += deliver(app, hospital.digest(summary["digestId"]))
    return {
        "digestId": digest["digestId"],
        "created": created,
        "sourceStatus": digest["sourceStatus"],
        "counts": digest["counts"],
        "deliveries": deliveries,
    }
