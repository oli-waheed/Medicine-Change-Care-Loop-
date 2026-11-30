"""Feature 017: the read-only medicine intelligence API, version 1.

A stable, documented interface for other software (for example a pharmacy
system asking at dispensing time "any recent change or shortage for this
VNR?"). It answers about medicines only: it never receives or returns patient
data, never changes anything and never judges clinical significance.

Every answer has the same envelope: ``apiVersion``, ``generatedAt``, ``source``
(the catalogue release and shortage file used), ``licence`` and ``data``.
When ``MEDICINE_API_KEY`` is set, requests need it in the ``X-API-Key`` header.
"""

import hmac
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from ..services.medicine_catalogue import CatalogueUnavailableError
from ..services.medicine_links import LinkIndexCache, links_for
from ..services.pipeline_store import _as_utc
from ..services.source_cleanup_labels import cleanup_label
from ..services.supply_signals import StoredShortageFiles, supply_signals
from .medicine_catalogue import catalogue_service

API_VERSION = "1.0"
MAX_PAGE_SIZE = 200
LICENCE = {
    "licence": "CC BY 4.0",
    "attribution": (
        "Source: Basic register for medicinal products and shortage data, Finnish "
        "Medicines Agency Fimea, CC BY 4.0. Comparisons and links are this project's, "
        "not Fimea's."
    ),
}
NOTICE = (
    "Medicine information only. No patient data is received or returned. Nothing here "
    "is a clinical judgement, and a medicine not listed as short is not shown to be "
    "available."
)


def require_api_key(request: Request) -> None:
    expected = request.app.state.source_release_config.api_key
    if expected is None:
        return
    given = request.headers.get("X-API-Key", "")
    if not hmac.compare_digest(given.encode(), expected.encode()):
        raise HTTPException(
            status_code=401,
            detail={"code": "API_KEY_REQUIRED", "message": "A valid X-API-Key is required."},
        )


router = APIRouter(
    prefix="/api/v1", tags=["medicine-intelligence-v1"], dependencies=[Depends(require_api_key)]
)


def _active_shortages(app):
    from .medicine_shortages import _reader

    try:
        return _reader(app).active(app.state.store)
    except (ValueError, OSError):
        return None


def _baseline(app):
    try:
        return catalogue_service(app).get_baseline()
    except (ValueError, OSError):
        return None


def _envelope(app, data, *, baseline=None, shortages=None) -> dict:
    return {
        "apiVersion": API_VERSION,
        "generatedAt": datetime.now(UTC).isoformat(),
        "source": {
            "catalogueRelease": (
                {
                    "releaseId": baseline.release_id,
                    "releaseDate": baseline.capture.source_order_value,
                }
                if baseline is not None
                else None
            ),
            "shortageFile": (
                {
                    "captureReference": shortages.capture.checksum,
                    "lastRetrievedAt": _as_utc(shortages.capture.last_retrieved_at).isoformat(),
                }
                if shortages is not None
                else None
            ),
        },
        **LICENCE,
        "notice": NOTICE,
        "data": data,
    }


def _require_baseline(app):
    baseline = _baseline(app)
    if baseline is None:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "CATALOGUE_UNAVAILABLE",
                "message": "No validated source release with verified chronology is available.",
            },
        )
    return baseline


def _index(app, baseline):
    cache = getattr(app.state, "link_index_cache", None)
    if cache is None:
        cache = app.state.link_index_cache = LinkIndexCache()
    return cache.get(baseline.release_id, baseline.snapshots)


def _files(app) -> StoredShortageFiles:
    files = getattr(app.state, "stored_shortage_files", None)
    if files is None:
        files = app.state.stored_shortage_files = StoredShortageFiles()
    return files


def _value(field):
    return {"state": field.state.value, "value": field.value, "attributes": dict(field.attributes)}


def _package(snapshot) -> dict:
    return {
        "pakkaustunnus": snapshot.pakkaustunnus,
        "vnr": _value(snapshot.vnr_numero),
        "productReference": snapshot.product_reference.value,
        "name": _value(snapshot.product.kauppanimi),
        "strength": _value(snapshot.product.vahvuus),
        "form": _value(snapshot.product.laakemuoto),
        "atc": _value(snapshot.product.atc_koodi),
        "packageSizeText": _value(snapshot.package.pakkauskoko_teksti),
        "onMarket": _value(snapshot.package.availability.kaupan),
    }


def _event(pair, event) -> dict:
    label = cleanup_label(event.changes)
    return {
        "pakkaustunnus": event.pakkaustunnus,
        "priorReleaseDate": pair.prior_release_date,
        "currentReleaseDate": pair.current_release_date,
        "kind": event.kind,
        "changedFields": [change["field"] for change in event.changes],
        "cleanupLabel": label.value if label else None,
    }


def _supply(app, baseline, anchors, shortages) -> dict:
    return supply_signals(
        store=app.state.store,
        files=_files(app),
        index=_index(app, baseline),
        anchors=anchors,
        active=shortages,
        today=datetime.now(UTC).date(),
    )


@router.get("")
def index(request: Request) -> dict:
    """What this API offers, and which sources it answers from."""
    app = request.app
    return _envelope(
        app,
        {
            "authentication": (
                "apiKey (X-API-Key)"
                if app.state.source_release_config.api_key is not None
                else "none (prototype)"
            ),
            "endpoints": [
                "GET /api/v1/vnr/{vnr}",
                "GET /api/v1/packages/{pakkaustunnus}",
                "GET /api/v1/changes?since=YYYY-MM-DD&kind=&page=&pageSize=",
                "GET /api/v1/shortages?vnr=&valid=&page=&pageSize=",
                "GET /api/v1/quality-checks",
            ],
            "documentation": "/docs (OpenAPI) and specs/017-medicine-intelligence-api",
        },
        baseline=_baseline(app),
        shortages=_active_shortages(app),
    )


@router.get("/vnr/{vnr}")
def by_vnr(request: Request, vnr: str) -> dict:
    """Dispensing-time check: packages with this VNR, its shortage rows and recent changes."""
    app = request.app
    baseline = _require_baseline(app)
    shortages = _active_shortages(app)
    index = _index(app, baseline)
    packages = index.packages_by_vnr.get(vnr, ())
    rows = [r for r in shortages.records if r.vnr == vnr] if shortages is not None else []
    if not packages and not rows:
        raise HTTPException(
            status_code=404,
            detail={"code": "VNR_NOT_FOUND", "releaseId": baseline.release_id},
        )
    changes = [
        _event(pair, event)
        for package in packages
        for pair, event in app.state.store.package_history_events(package.pakkaustunnus)
    ]
    changes.sort(key=lambda item: item["currentReleaseDate"] or "", reverse=True)
    supply = _supply(app, baseline, packages, shortages) if packages else None
    return _envelope(
        app,
        {
            "vnr": vnr,
            "packages": [_package(p) for p in packages],
            "shortageStatus": (
                supply["status"]
                if supply
                else ("LISTED" if rows else "NO_FILE" if shortages is None else "NOT_LISTED")
            ),
            "shortageRows": supply["current"] if supply else [],
            "recentChanges": changes[:20],
        },
        baseline=baseline,
        shortages=shortages,
    )


@router.get("/packages/{pakkaustunnus}")
def package(request: Request, pakkaustunnus: str) -> dict:
    """One package: its fields, recorded changes, supply facts and link counts."""
    app = request.app
    baseline = _require_baseline(app)
    try:
        view = catalogue_service(app).package(pakkaustunnus)
    except CatalogueUnavailableError as error:
        raise HTTPException(status_code=503, detail={"code": "CATALOGUE_UNAVAILABLE"}) from error
    if view is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "PACKAGE_NOT_FOUND", "releaseId": baseline.release_id},
        )
    shortages = _active_shortages(app)
    anchors = (view.snapshot,)
    supply = _supply(app, baseline, anchors, shortages)
    groups = links_for(
        _index(app, baseline),
        anchors,
        shortages=shortages.records if shortages is not None else None,
    )
    return _envelope(
        app,
        {
            "package": _package(view.snapshot),
            "recentChanges": [
                _event(pair, event)
                for pair, event in app.state.store.package_history_events(pakkaustunnus)
            ][:20],
            "supply": {
                key: supply[key]
                for key in ("status", "vnrs", "current", "listings", "register", "related")
            },
            "links": [
                {"id": g["id"], "certainty": g["certainty"], "total": g["total"]} for g in groups
            ],
        },
        baseline=baseline,
        shortages=shortages,
    )


def _paging(page: int, page_size: int) -> None:
    if page < 1 or not 1 <= page_size <= MAX_PAGE_SIZE:
        raise HTTPException(
            status_code=422,
            detail=f"page must be at least 1 and pageSize between 1 and {MAX_PAGE_SIZE}.",
        )


@router.get("/changes")
def changes(
    request: Request,
    since: str | None = None,
    kind: str | None = None,
    page: int = 1,
    page_size: int = Query(50, alias="pageSize"),
) -> dict:
    """Recorded package changes of all compared releases, newest release first."""
    _paging(page, page_size)
    if since is not None:
        try:
            datetime.strptime(since, "%Y-%m-%d")
        except ValueError as error:
            raise HTTPException(status_code=422, detail="since must be YYYY-MM-DD.") from error
    if kind is not None and kind not in {"FIELDS_CHANGED", "NO_LONGER_PRESENT", "NEWLY_PRESENT"}:
        raise HTTPException(status_code=422, detail="Unknown kind.")
    app = request.app
    total, rows = app.state.store.package_history_changes(
        since=since, kind=kind, offset=(page - 1) * page_size, limit=page_size
    )
    return _envelope(
        app,
        {
            "total": total,
            "page": page,
            "pageSize": page_size,
            "items": [_event(pair, event) for pair, event in rows],
        },
        baseline=_baseline(app),
        shortages=_active_shortages(app),
    )


@router.get("/shortages")
def shortages(
    request: Request,
    vnr: str | None = None,
    valid: str | None = None,
    page: int = 1,
    page_size: int = Query(50, alias="pageSize"),
) -> dict:
    """Rows of the active shortage file as published, with catalogue packages by VNR."""
    _paging(page, page_size)
    app = request.app
    active = _active_shortages(app)
    baseline = _baseline(app)
    if active is None:
        raise HTTPException(
            status_code=503,
            detail={"code": "SHORTAGES_UNAVAILABLE", "message": "No shortage file is stored."},
        )
    rows = [
        r
        for r in active.records
        if (vnr is None or r.vnr == vnr) and (valid is None or r.valid == valid)
    ]
    index = _index(app, baseline) if baseline is not None else None
    start = (page - 1) * page_size
    return _envelope(
        app,
        {
            "total": len(rows),
            "page": page,
            "pageSize": page_size,
            "items": [
                {
                    "line": r.line,
                    "vnr": r.vnr,
                    "valid": r.valid,
                    "unavailableFrom": r.unavailable_from,
                    "endingDate": r.ending_date,
                    "notificationDate": r.notification_date,
                    "updated": r.updated,
                    "company": r.company,
                    "packages": (
                        [p.pakkaustunnus for p in index.packages_by_vnr.get(r.vnr, ())]
                        if index is not None
                        else None
                    ),
                }
                for r in rows[start : start + page_size]
            ],
        },
        baseline=baseline,
        shortages=active,
    )


@router.get("/quality-checks")
def quality_checks(request: Request) -> dict:
    """Automatic checks of each compared release pair (features 010 and 014)."""
    app = request.app
    return _envelope(
        app,
        {"items": app.state.store.quality_check_payloads()},
        baseline=_baseline(app),
        shortages=_active_shortages(app),
    )
