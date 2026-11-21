"""Feature 019: the simulated hospital pharmacy's settings, digests and review steps.

These are the first operations that change configuration (constitution 1.2.0).
Each change names the person's initials and is recorded. Digests and steps are
stored once and never rewritten; nothing here changes a review case.
"""

from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from ..domain.case_status_event import _INITIALS
from ..services.hospital_store import HospitalPharmacyStore, StepError
from ..services.pipeline_store import _as_utc
from ..workflows.hospital_digest import generate_and_deliver

router = APIRouter(prefix="/api/hospital-pharmacy", tags=["hospital-pharmacy"])


def _hospital(request: Request) -> HospitalPharmacyStore:
    return HospitalPharmacyStore(request.app.state.store)


def _initials(value: str) -> str:
    value = value.strip()
    if not _INITIALS.fullmatch(value):
        raise HTTPException(
            status_code=422,
            detail={"code": "INVALID_INITIALS", "message": "Initials must be 1–10 letters."},
        )
    return value.upper()


def _invalid(error: Exception) -> HTTPException:
    return HTTPException(status_code=422, detail={"code": "INVALID", "message": str(error)})


def _overview(hospital: HospitalPharmacyStore) -> dict:
    pharmacy = hospital.pharmacy()
    return {
        "pharmacy": {
            "pharmacyId": pharmacy.pharmacy_id,
            "name": pharmacy.name,
            "recipients": pharmacy.recipients,
            "enabled": pharmacy.enabled,
            "updatedAt": _as_utc(pharmacy.updated_at).isoformat(),
            "updatedBy": pharmacy.updated_by,
        },
        "interests": [
            {
                "interestId": row.interest_id,
                "kind": row.kind,
                "value": row.value,
                "label": row.label,
                "createdAt": _as_utc(row.created_at).isoformat(),
                "createdBy": row.created_by,
            }
            for row in hospital.interest_rows()
        ],
        "configurationChanges": hospital.configuration_changes(),
        "notice": (
            "Simulated hospital pharmacy. E-mails go to a local outbox only, and only to "
            "simulated addresses. A medicine interest is a list of medicines to monitor, "
            "not hospital stock."
        ),
    }


@router.get("")
def get_pharmacy(request: Request) -> dict:
    return _overview(_hospital(request))


class Settings(BaseModel):
    name: str = Field(max_length=200)
    recipients: list[str] = Field(max_length=50)
    enabled: bool
    initials: str = Field(max_length=20)


@router.put("")
def put_pharmacy(request: Request, body: Settings) -> dict:
    hospital = _hospital(request)
    try:
        hospital.update_pharmacy(
            name=body.name,
            recipients=body.recipients,
            enabled=body.enabled,
            initials=_initials(body.initials),
        )
    except ValueError as error:
        raise _invalid(error) from error
    return _overview(hospital)


class NewInterest(BaseModel):
    kind: Literal["ATC_PREFIX", "SUBSTANCE_CODE", "VNR"]
    value: str = Field(max_length=60)
    label: str = Field(max_length=200)
    initials: str = Field(max_length=20)


@router.post("/interests", status_code=201)
def add_interest(request: Request, body: NewInterest) -> dict:
    hospital = _hospital(request)
    try:
        hospital.add_interest(
            kind=body.kind, value=body.value, label=body.label, initials=_initials(body.initials)
        )
    except ValueError as error:
        raise _invalid(error) from error
    return _overview(hospital)


@router.delete("/interests/{interest_id}")
def remove_interest(request: Request, interest_id: str, initials: str = Query("")) -> dict:
    hospital = _hospital(request)
    if not hospital.remove_interest(interest_id, _initials(initials)):
        raise HTTPException(status_code=404, detail={"code": "INTEREST_NOT_FOUND"})
    return _overview(hospital)


@router.get("/digests")
def list_digests(request: Request) -> dict:
    return {"digests": _hospital(request).digests()}


@router.get("/digests/{digest_id}")
def get_digest(request: Request, digest_id: str) -> dict:
    hospital = _hospital(request)
    digest = hospital.digest(digest_id)
    if digest is None:
        raise HTTPException(status_code=404, detail={"code": "DIGEST_NOT_FOUND"})
    return {
        **digest,
        "steps": hospital.steps(digest_id),
        "deliveries": hospital.deliveries(digest_id),
    }


@router.post("/digests/generate")
def generate_digest(request: Request) -> dict:
    """Make today's digest now (stored once) and deliver it to the local outbox."""
    return generate_and_deliver(request.app, trigger="BUTTON")


class NewStep(BaseModel):
    step: Literal["REVIEWED", "COMMUNICATED", "NO_COMMUNICATION_NEEDED"]
    initials: str = Field(max_length=20)
    department: str | None = Field(default=None, max_length=200)
    note: str | None = Field(default=None, max_length=2000)


@router.post("/digests/{digest_id}/items/{item_id}/steps", status_code=201)
def add_step(request: Request, digest_id: str, item_id: str, body: NewStep) -> dict:
    hospital = _hospital(request)
    try:
        step = hospital.add_step(
            digest_id=digest_id,
            item_id=item_id,
            step=body.step,
            initials=_initials(body.initials),
            department=body.department,
            note=body.note,
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail={"code": str(error)}) from error
    except StepError as error:
        raise HTTPException(
            status_code=422, detail={"code": "INVALID_STEP", "message": str(error)}
        ) from error
    return step


@router.get("/deliveries")
def list_deliveries(request: Request) -> dict:
    return {"deliveries": _hospital(request).deliveries()}
