"""Feature 019: storage for the simulated hospital pharmacy, its digests and deliveries.

Kept apart from Fimea source data and from review cases (constitution 1.2.0):
configuration, digests, steps and deliveries live in their own tables.
"""

import hashlib
import json
from datetime import UTC, datetime

from sqlalchemy import select

from ..models import (
    ConfigurationChangeRow,
    DailyDigestRow,
    DigestDeliveryRow,
    DigestStepRow,
    HospitalPharmacyRow,
    MedicineInterestRow,
)
from .hospital_digest import Interest, validate_interest, validate_recipient
from .pipeline_store import PipelineStore, _as_utc

PHARMACY_ID = "SIM-HOSPITAL-PHARMACY"
DEFAULT_NAME = "Simulated Hospital Pharmacy"
DEFAULT_RECIPIENTS = ["pharmacy@sim-hospital.example.invalid"]
# Example interests so the demo shows something; a pharmacist changes them.
DEFAULT_INTERESTS = (
    ("ATC_PREFIX", "C01", "Cardiology (example): cardiac therapy, ATC C01"),
    ("ATC_PREFIX", "L01", "Oncology (example): antineoplastic agents, ATC L01"),
    ("ATC_PREFIX", "N01", "Anaesthesia and intensive care (example): anaesthetics, ATC N01"),
)


class StepError(ValueError):
    """A review or communication step that breaks the step rules."""


def _id(*parts) -> str:
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()[:40]


class HospitalPharmacyStore:
    def __init__(self, store: PipelineStore) -> None:
        self._store = store

    def _session(self):
        return self._store._session()

    # --- configuration ----------------------------------------------------------

    def pharmacy(self) -> HospitalPharmacyRow:
        """The simulated pharmacy; created with example settings on first use."""
        with self._session() as session, session.begin():
            row = session.get(HospitalPharmacyRow, PHARMACY_ID)
            if row is None:
                now = datetime.now(UTC)
                row = HospitalPharmacyRow(
                    pharmacy_id=PHARMACY_ID,
                    name=DEFAULT_NAME,
                    recipients=list(DEFAULT_RECIPIENTS),
                    enabled=True,
                    updated_at=now,
                    updated_by=None,
                )
                session.add(row)
                for kind, value, label in DEFAULT_INTERESTS:
                    session.add(
                        MedicineInterestRow(
                            interest_id="INT-" + _id(kind, value),
                            kind=kind,
                            value=value,
                            label=label,
                            created_at=now,
                            created_by="SYSTEM",
                        )
                    )
            return row

    def update_pharmacy(
        self, *, name: str, recipients: list[str], enabled: bool, initials: str
    ) -> HospitalPharmacyRow:
        name = " ".join(name.split())
        if not 1 <= len(name) <= 120:
            raise ValueError("The name must be 1–120 characters.")
        cleaned = []
        for address in recipients:
            address = validate_recipient(address)
            if address not in cleaned:
                cleaned.append(address)
        if len(cleaned) > 20:
            raise ValueError("At most 20 recipients.")
        self.pharmacy()
        with self._session() as session, session.begin():
            row = session.get(HospitalPharmacyRow, PHARMACY_ID)
            before = {"name": row.name, "recipients": row.recipients, "enabled": row.enabled}
            row.name, row.recipients, row.enabled = name, cleaned, enabled
            row.updated_at, row.updated_by = datetime.now(UTC), initials
            session.add(
                ConfigurationChangeRow(
                    occurred_at=row.updated_at,
                    initials=initials,
                    action="SETTINGS_CHANGED",
                    detail={
                        "before": before,
                        "after": {"name": name, "recipients": cleaned, "enabled": enabled},
                    },
                )
            )
            return row

    def interests(self) -> list[Interest]:
        self.pharmacy()
        with self._session() as session:
            rows = session.scalars(
                select(MedicineInterestRow).order_by(
                    MedicineInterestRow.kind, MedicineInterestRow.value
                )
            ).all()
            return [Interest(r.interest_id, r.kind, r.value, r.label) for r in rows]

    def interest_rows(self) -> list[MedicineInterestRow]:
        self.pharmacy()
        with self._session() as session:
            return list(
                session.scalars(
                    select(MedicineInterestRow).order_by(
                        MedicineInterestRow.kind, MedicineInterestRow.value
                    )
                )
            )

    def add_interest(self, *, kind: str, value: str, label: str, initials: str):
        value, label = validate_interest(kind, value, label)
        self.pharmacy()
        interest_id = "INT-" + _id(kind, value)
        with self._session() as session, session.begin():
            if session.get(MedicineInterestRow, interest_id) is not None:
                raise ValueError("This medicine interest already exists.")
            row = MedicineInterestRow(
                interest_id=interest_id,
                kind=kind,
                value=value,
                label=label,
                created_at=datetime.now(UTC),
                created_by=initials,
            )
            session.add(row)
            session.add(
                ConfigurationChangeRow(
                    occurred_at=row.created_at,
                    initials=initials,
                    action="INTEREST_ADDED",
                    detail={
                        "interestId": interest_id,
                        "kind": kind,
                        "value": value,
                        "label": label,
                    },
                )
            )
            return row

    def remove_interest(self, interest_id: str, initials: str) -> bool:
        with self._session() as session, session.begin():
            row = session.get(MedicineInterestRow, interest_id)
            if row is None:
                return False
            session.delete(row)
            session.add(
                ConfigurationChangeRow(
                    occurred_at=datetime.now(UTC),
                    initials=initials,
                    action="INTEREST_REMOVED",
                    detail={
                        "interestId": interest_id,
                        "kind": row.kind,
                        "value": row.value,
                        "label": row.label,
                    },
                )
            )
            return True

    def configuration_changes(self, limit: int = 20) -> list[dict]:
        with self._session() as session:
            rows = session.scalars(
                select(ConfigurationChangeRow)
                .order_by(
                    ConfigurationChangeRow.occurred_at.desc(), ConfigurationChangeRow.id.desc()
                )
                .limit(limit)
            ).all()
            return [
                {
                    "occurredAt": _as_utc(r.occurred_at).isoformat(),
                    "initials": r.initials,
                    "action": r.action,
                    "detail": r.detail,
                }
                for r in rows
            ]

    # --- digests ------------------------------------------------------------------

    def record_digest(self, payload: dict, trigger: str) -> bool:
        """Store a digest once; returns False if the same digest already exists."""
        with self._session() as session, session.begin():
            if session.get(DailyDigestRow, payload["digestId"]) is not None:
                return False
            session.add(
                DailyDigestRow(
                    digest_id=payload["digestId"],
                    digest_date=payload["digestDate"],
                    created_at=datetime.fromisoformat(payload["createdAt"]),
                    trigger=trigger,
                    payload=payload,
                )
            )
            return True

    def digest(self, digest_id: str) -> dict | None:
        with self._session() as session:
            row = session.get(DailyDigestRow, digest_id)
            return None if row is None else {**row.payload, "trigger": row.trigger}

    def digests(self, limit: int = 60) -> list[dict]:
        with self._session() as session:
            rows = session.scalars(
                select(DailyDigestRow).order_by(DailyDigestRow.created_at.desc()).limit(limit)
            ).all()
            return [
                {
                    "digestId": r.digest_id,
                    "digestDate": r.digest_date,
                    "createdAt": _as_utc(r.created_at).isoformat(),
                    "trigger": r.trigger,
                    "sourceStatus": r.payload["sourceStatus"],
                    "counts": r.payload["counts"],
                }
                for r in rows
            ]

    # --- review and communication steps --------------------------------------------

    def add_step(
        self,
        *,
        digest_id: str,
        item_id: str,
        step: str,
        initials: str,
        department: str | None,
        note: str | None,
    ) -> dict:
        payload = self.digest(digest_id)
        if payload is None:
            raise LookupError("DIGEST_NOT_FOUND")
        if item_id not in {item["itemId"] for item in payload["items"]}:
            raise LookupError("ITEM_NOT_FOUND")
        department = " ".join((department or "").split()) or None
        note = (note or "").strip() or None
        if step == "COMMUNICATED" and department is None:
            raise StepError("Name the department the information was communicated to.")
        if step != "COMMUNICATED" and department is not None:
            raise StepError("A department is recorded only with a communication step.")
        if step == "NO_COMMUNICATION_NEEDED" and note is None:
            raise StepError("A note is required when no communication is needed.")
        if department is not None and len(department) > 80:
            raise StepError("The department name can be at most 80 characters.")
        if note is not None and len(note) > 1000:
            raise StepError("The note can be at most 1000 characters.")
        occurred = datetime.now(UTC)
        row = DigestStepRow(
            step_id="STEP-" + _id(digest_id, item_id, step, occurred.isoformat(), initials),
            digest_id=digest_id,
            item_id=item_id,
            step=step,
            department=department,
            initials=initials,
            note=note,
            occurred_at=occurred,
        )
        with self._session() as session, session.begin():
            session.add(row)
        return _step(row)

    def steps(self, digest_id: str) -> list[dict]:
        with self._session() as session:
            rows = session.scalars(
                select(DigestStepRow)
                .where(DigestStepRow.digest_id == digest_id)
                .order_by(DigestStepRow.occurred_at, DigestStepRow.step_id)
            ).all()
            return [_step(r) for r in rows]

    # --- deliveries -------------------------------------------------------------------

    def delivery(self, digest_id: str, recipient: str) -> DigestDeliveryRow | None:
        with self._session() as session:
            return session.get(DigestDeliveryRow, "DLV-" + _id(digest_id, recipient))

    def record_attempt(
        self,
        *,
        digest_id: str,
        recipient: str,
        ok: bool,
        error: str | None,
        outbox_file: str | None,
    ) -> DigestDeliveryRow:
        delivery_id = "DLV-" + _id(digest_id, recipient)
        now = datetime.now(UTC)
        with self._session() as session, session.begin():
            row = session.get(DigestDeliveryRow, delivery_id)
            if row is None:
                row = DigestDeliveryRow(
                    delivery_id=delivery_id,
                    digest_id=digest_id,
                    recipient=recipient,
                    status="FAILED",
                    attempts=0,
                    last_attempt_at=now,
                )
                session.add(row)
            row.attempts += 1
            row.last_attempt_at = now
            row.status = "SENT" if ok else "FAILED"
            row.error = None if ok else error
            if ok:
                row.sent_at, row.outbox_file = now, outbox_file
            return row

    def deliveries(self, digest_id: str | None = None, limit: int = 100) -> list[dict]:
        with self._session() as session:
            query = select(DigestDeliveryRow).order_by(DigestDeliveryRow.last_attempt_at.desc())
            if digest_id is not None:
                query = query.where(DigestDeliveryRow.digest_id == digest_id)
            rows = session.scalars(query.limit(limit)).all()
            return [
                {
                    "deliveryId": r.delivery_id,
                    "digestId": r.digest_id,
                    "recipient": r.recipient,
                    "status": r.status,
                    "attempts": r.attempts,
                    "lastAttemptAt": _as_utc(r.last_attempt_at).isoformat(),
                    "sentAt": _as_utc(r.sent_at).isoformat() if r.sent_at else None,
                    "error": r.error,
                    "outboxFile": r.outbox_file,
                }
                for r in rows
            ]


def _step(row: DigestStepRow) -> dict:
    return {
        "stepId": row.step_id,
        "itemId": row.item_id,
        "step": row.step,
        "department": row.department,
        "initials": row.initials,
        "note": row.note,
        "occurredAt": _as_utc(row.occurred_at).isoformat(),
    }
