"""Feature 019: the hospital pharmacy's daily medicine availability digest.

The digest lists, for the medicines the pharmacy monitors (its "medicine
interests": ATC prefixes, active-substance codes or VNRs, configured by a
pharmacist), the shortage rows of Fimea's file sorted into new, changed,
ongoing and ended, with other catalogue products that have the same active
substances and how they differ in strength, form and route.

It is information for the pharmacy's own review. It says nothing about
hospital stock, never names a preferred product, and never suggests using one
product in place of another. Simulated pharmacy and recipients only
(constitution 1.2.0).
"""

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from ..domain.medicine_snapshot import MedicineSnapshot
from ..domain.source_field import SourceField
from .medicine_links import LinkIndex, _display, _fold, _substance_code
from .medicine_shortages import ShortageRecord
from .shortage_review_cases import COMPARED_COLUMNS

ALGORITHM_VERSION = "019.1"
INTEREST_KINDS = ("ATC_PREFIX", "SUBSTANCE_CODE", "VNR")
STEP_KINDS = ("REVIEWED", "COMMUNICATED", "NO_COMMUNICATION_NEEDED")
ITEM_KINDS = ("NEW", "CHANGED", "ENDED", "ONGOING", "LISTED")
SAME_SUBSTANCE_LIMIT = 20
# A shortage file older than this when the digest is made is not "current".
CURRENT_SOURCE_AGE = timedelta(hours=36)

NOTICE = (
    "National shortage information reported to Fimea, for the hospital pharmacy's "
    "review. It does not show hospital stock: a medicine not listed is not shown to be "
    "available. Products with the same active substance are catalogue links only; "
    "differences in strength, form and route are shown, and nothing here says that one "
    "product can be used in place of another."
)

_ATC = re.compile(r"[A-Z](\d{2}([A-Z]([A-Z](\d{2})?)?)?)?")
_CODE = re.compile(r"[A-Za-z0-9-]{1,40}")
_VNR = re.compile(r"[A-Za-z0-9-]{1,20}")
_EMAIL = re.compile(r"[^@\s]+@([A-Za-z0-9-]+\.)+([A-Za-z]{2,})")
# Only addresses that can never reach a real person (RFC 2606 / RFC 6761).
_SIMULATED_DOMAINS = (".invalid", ".example", "example.com", "example.org", "example.net")


def validate_interest(kind: str, value: str, label: str) -> tuple[str, str]:
    """Normalised ``(value, label)``; raises ValueError with a readable message."""
    value, label = value.strip(), " ".join(label.split())
    if kind not in INTEREST_KINDS:
        raise ValueError(f"Kind must be one of {', '.join(INTEREST_KINDS)}.")
    if kind == "ATC_PREFIX":
        value = value.upper()
        if not _ATC.fullmatch(value):
            raise ValueError("An ATC prefix looks like C, C03 or C03CA (letters and digits).")
    elif kind == "SUBSTANCE_CODE" and not _CODE.fullmatch(value):
        raise ValueError("An active-substance code is 1–40 letters, digits or hyphens.")
    elif kind == "VNR" and not _VNR.fullmatch(value):
        raise ValueError("A VNR is 1–20 letters, digits or hyphens.")
    if not 1 <= len(label) <= 80:
        raise ValueError("The label must be 1–80 characters.")
    return value, label


def validate_recipient(address: str) -> str:
    address = address.strip().lower()
    if not _EMAIL.fullmatch(address):
        raise ValueError(f"Not an e-mail address: {address!r}.")
    if not address.endswith(_SIMULATED_DOMAINS):
        raise ValueError(
            "Only simulated addresses are allowed in the prototype (domains ending in "
            ".invalid or .example, or example.com/.org/.net)."
        )
    return address


@dataclass(frozen=True, slots=True)
class Interest:
    interest_id: str
    kind: str
    value: str
    label: str


def _hash(*parts) -> str:
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()


def _source_value(field: SourceField) -> dict:
    return {"state": field.state.value, "value": field.value, "attributes": dict(field.attributes)}


def _atc_keys(snapshot: MedicineSnapshot) -> set[str]:
    atc = snapshot.product.atc_koodi
    attributes = dict(atc.attributes)
    return {key.upper() for key in (atc.value, attributes.get("id")) if key}


def _matches(snapshot: MedicineSnapshot, interest: Interest) -> bool:
    if interest.kind == "VNR":
        return snapshot.vnr_numero.value == interest.value
    if interest.kind == "SUBSTANCE_CODE":
        return any(_substance_code(s) == interest.value for s in snapshot.active_substances)
    return any(key.startswith(interest.value) for key in _atc_keys(snapshot))


def _row(record: ShortageRecord | None) -> dict | None:
    if record is None:
        return None
    return {
        "line": record.line,
        "vnr": record.vnr,
        "valid": record.valid,
        "unavailableFrom": record.unavailable_from,
        "endingDate": record.ending_date,
        "notificationDate": record.notification_date,
        "updated": record.updated,
        "company": record.company,
    }


def _route_keys(snapshot: MedicineSnapshot) -> tuple[str, ...]:
    return tuple(
        sorted(
            dict(r.attributes).get("id") or _fold(_display(r)) for r in snapshot.product.antoreitti
        )
    )


def _form_key(snapshot: MedicineSnapshot) -> str:
    form = snapshot.product.laakemuoto
    return dict(form.attributes).get("id") or _fold(_display(form))


def _same_substance(index: LinkIndex, anchors: tuple[MedicineSnapshot, ...]) -> dict:
    """Products with exactly the same active-substance codes, and how they differ."""
    references = {a.product_reference.value or "" for a in anchors}
    codes = set().union(*(index.codes_by_product.get(ref, frozenset()) for ref in references))
    if not codes:
        return {
            "certainty": "MISSING",
            "basis": "No active-substance code in the source, so no products can be linked.",
            "total": 0,
            "items": [],
        }
    anchor = anchors[0]
    others = sorted(
        ref
        for ref, ref_codes in index.codes_by_product.items()
        if ref_codes == frozenset(codes) and ref not in references
    )
    items = []
    for ref in others[:SAME_SUBSTANCE_LIMIT]:
        first = index.packages_by_product[ref][0]
        items.append(
            {
                "productReference": ref,
                "name": _source_value(first.product.kauppanimi),
                "strength": _source_value(first.product.vahvuus),
                "form": _source_value(first.product.laakemuoto),
                "routes": [_source_value(r) for r in first.product.antoreitti],
                "sameStrength": _fold(first.product.vahvuus.value or "")
                == _fold(anchor.product.vahvuus.value or ""),
                "sameForm": _form_key(first) == _form_key(anchor),
                "sameRoute": _route_keys(first) == _route_keys(anchor),
                "packageCount": len(index.packages_by_product[ref]),
            }
        )
    return {
        "certainty": "VERIFIED",
        "basis": "Exactly the same set of active-substance codes (Aine id). Catalogue links only.",
        "total": len(others),
        "items": items,
    }


def _kind(before: ShortageRecord | None, after: ShortageRecord | None, has_previous: bool):
    if not has_previous:
        return "LISTED", ()
    if before is None:
        return "NEW", ()
    if after is None:
        return "ENDED", ()
    changed = tuple(
        column
        for attribute, column in COMPARED_COLUMNS
        if getattr(before, attribute) != getattr(after, attribute)
    )
    return ("CHANGED", changed) if changed else ("ONGOING", ())


def build_digest(
    *,
    digest_date: str,
    interests: list[Interest],
    index: LinkIndex | None,
    release: dict | None,
    active,
    previous,
    now: datetime,
) -> dict:
    """The digest payload. ``active``/``previous`` are ``ShortageFile`` or None."""
    interest_key = sorted((i.kind, i.value) for i in interests)
    digest_id = (
        "DIGEST-"
        + _hash(
            digest_date,
            active.capture.checksum if active else None,
            previous.capture.checksum if previous else None,
            release["releaseId"] if release else None,
            interest_key,
            ALGORITHM_VERSION,
        )[:40]
    )

    problems = []
    if active is None:
        problems.append("No shortage file has been downloaded.")
    else:
        last = active.capture.last_retrieved_at
        last = last.replace(tzinfo=UTC) if last.tzinfo is None else last
        if now - last > CURRENT_SOURCE_AGE:
            problems.append(
                f"The newest shortage file was downloaded {last.isoformat()}, more than "
                f"{int(CURRENT_SOURCE_AGE.total_seconds() // 3600)} hours ago."
            )
    if index is None:
        problems.append("No catalogue release is available, so VNRs cannot be matched.")
    if not interests:
        problems.append("No medicine interests are configured.")

    items = []
    if active is not None and index is not None and interests:
        now_rows = {r.vnr: r for r in active.records}
        before_rows = {r.vnr: r for r in previous.records} if previous is not None else {}
        for vnr in list(now_rows) + [v for v in before_rows if v not in now_rows]:
            packages = index.packages_by_vnr.get(vnr, ())
            matched = [i for i in interests if any(_matches(p, i) for p in packages)]
            if not matched:
                continue
            kind, changed = _kind(before_rows.get(vnr), now_rows.get(vnr), previous is not None)
            products = {p.product_reference.value for p in packages}
            uncertain = []
            if len(products) > 1:
                uncertain.append(
                    f"This VNR belongs to {len(products)} product records; check which one "
                    "the hospital uses."
                )
            items.append(
                {
                    "itemId": "ITEM-" + _hash(digest_id, vnr)[:32],
                    "vnr": vnr,
                    "kind": kind,
                    "changedColumns": list(changed),
                    "row": _row(now_rows.get(vnr)),
                    "previousRow": _row(before_rows.get(vnr)),
                    "packages": [
                        {
                            "pakkaustunnus": p.pakkaustunnus,
                            "productReference": p.product_reference.value,
                            "name": _source_value(p.product.kauppanimi),
                            "strength": _source_value(p.product.vahvuus),
                            "form": _source_value(p.product.laakemuoto),
                            "packageSizeText": _source_value(p.package.pakkauskoko_teksti),
                        }
                        for p in packages
                    ],
                    "matchedInterests": [
                        {
                            "interestId": i.interest_id,
                            "kind": i.kind,
                            "value": i.value,
                            "label": i.label,
                        }
                        for i in matched
                    ],
                    "sameSubstance": _same_substance(index, packages),
                    "uncertain": uncertain,
                }
            )
    order = {kind: n for n, kind in enumerate(ITEM_KINDS)}
    items.sort(key=lambda item: (order[item["kind"]], item["vnr"]))
    counts = Counter(item["kind"] for item in items)
    return {
        "digestId": digest_id,
        "digestDate": digest_date,
        "createdAt": now.isoformat(),
        "algorithmVersion": ALGORITHM_VERSION,
        "sourceStatus": "CURRENT" if not problems else "NOT_CURRENT",
        "sourceProblems": problems,
        "source": {
            "catalogueRelease": release,
            "shortageFile": (
                {
                    "captureReference": active.capture.checksum,
                    "lastRetrievedAt": (
                        active.capture.last_retrieved_at.replace(tzinfo=UTC)
                        if active.capture.last_retrieved_at.tzinfo is None
                        else active.capture.last_retrieved_at
                    ).isoformat(),
                }
                if active is not None
                else None
            ),
            "previousShortageFile": (
                {"captureReference": previous.capture.checksum} if previous is not None else None
            ),
        },
        "interests": [
            {"interestId": i.interest_id, "kind": i.kind, "value": i.value, "label": i.label}
            for i in interests
        ],
        "counts": {kind: counts.get(kind, 0) for kind in ITEM_KINDS},
        "notice": NOTICE,
        "items": items,
    }


KIND_TITLES = {
    "NEW": "New shortage reports",
    "CHANGED": "Changed shortage reports",
    "ENDED": "No longer in the shortage file",
    "ONGOING": "Ongoing (unchanged)",
    "LISTED": "Listed (no earlier file to compare with)",
}


def _name(item: dict) -> str:
    if not item["packages"]:
        return item["vnr"]
    first = item["packages"][0]
    parts = [first["name"]["value"] or "", first["strength"]["value"] or ""]
    return " ".join(part for part in parts if part) or item["vnr"]


def digest_email(digest: dict, pharmacy_name: str, link: str) -> tuple[str, str]:
    """Plain-text e-mail (subject, body). Ongoing items are counted, not listed."""
    status = "" if digest["sourceStatus"] == "CURRENT" else " - SOURCE NOT CURRENT"
    subject = (
        f"Daily medicine availability digest - {pharmacy_name} - {digest['digestDate']}{status}"
    )
    lines = [
        f"Daily medicine availability digest - {pharmacy_name}",
        f"Digest date: {digest['digestDate']}",
    ]
    file = digest["source"]["shortageFile"]
    lines.append(
        f"Shortage file downloaded: {file['lastRetrievedAt']}" if file else "No shortage file."
    )
    release = digest["source"]["catalogueRelease"]
    if release:
        lines.append(f"Basic Register release: {release.get('releaseDate')}")
    for problem in digest["sourceProblems"]:
        lines.append(f"SOURCE NOT CURRENT: {problem}")
    lines.append("")
    for kind in ("NEW", "CHANGED", "ENDED", "LISTED"):
        chosen = [item for item in digest["items"] if item["kind"] == kind]
        if not chosen:
            continue
        lines.append(f"{KIND_TITLES[kind]} ({len(chosen)})")
        for item in chosen:
            row = item["row"] or item["previousRow"] or {}
            lines.append(
                f"- {_name(item)} (VNR {item['vnr']}): unavailable from "
                f"{row.get('unavailableFrom') or '—'}, estimated end {row.get('endingDate') or '—'}"
                f", {row.get('company') or '—'}"
                + (
                    f"; changed: {', '.join(item['changedColumns'])}"
                    if item["changedColumns"]
                    else ""
                )
            )
            same = item["sameSubstance"]
            if same["total"]:
                lines.append(
                    f"  {same['total']} other catalogue products with the same active "
                    "substances (catalogue links only)."
                )
            lines.append(
                "  Monitored as: " + ", ".join(i["label"] for i in item["matchedInterests"])
            )
        lines.append("")
    ongoing = digest["counts"]["ONGOING"]
    if ongoing:
        lines.append(f"Ongoing, unchanged shortage reports: {ongoing} (see the full digest).")
    if not digest["items"]:
        lines.append("No shortage report concerns the monitored medicines.")
    release = (digest["source"].get("catalogueRelease") or {}).get("releaseDate")
    lines += [
        "",
        digest["notice"],
        "",
        "Sources: Fimea's open shortage data (Shortages.txt) and the Basic register for "
        f"medicinal products (release {release or 'unknown'}), Finnish Medicines Agency "
        "Fimea, CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). The grouping "
        "and comparison are this application's, not Fimea's.",
        "",
        f"Full digest: {link}",
        "",
        "Medicine Change Care Loop",
    ]
    return subject, "\n".join(lines) + "\n"
