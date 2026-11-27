"""Creating, updating, searching and de-duplicating leads."""
from datetime import date

from fastapi import HTTPException
from sqlalchemy import Select, func, or_, select, text
from sqlalchemy.orm import Session

from ..models import ConsentStatus, Lead
from ..schemas import LeadCreate, LeadUpdate
from . import activity, followups, pipeline
from .normalize import phone_key, text_key, website_key
from .timeutils import now

_DEDUP_LOCK = 4_820_117  # any constant; identifies the lock below

SORTS = {
    "business_name": func.lower(Lead.business_name),
    "industry": func.lower(Lead.industry),
    "city": func.lower(Lead.city),
    "status": Lead.status,
    "created_at": Lead.created_at,
    "last_contacted_at": Lead.last_contacted_at,
    "next_follow_up_date": Lead.next_follow_up_date,
}


class DuplicateLead(Exception):
    def __init__(self, matches: list[dict], blocking: bool):
        self.matches, self.blocking = matches, blocking


def lock_for_duplicates(db: Session) -> None:
    """Makes 'check then save' safe if two requests arrive together. Released on commit."""
    db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _DEDUP_LOCK})


def keys_for(values: dict) -> dict:
    return {
        "phone_key": phone_key(values.get("phone", "")),
        "whatsapp_key": phone_key(values.get("whatsapp", "")),
        "email_key": values.get("email", "").lower() or None,
        "website_key": website_key(values.get("website_url", "")),
        "name_key": text_key(values.get("business_name", "")),
        "city_key": text_key(values.get("city", "")),
    }


def find_duplicates(db: Session, keys: dict, exclude_id: int | None = None,
                    changed: set[str] | None = None) -> tuple[list[dict], list[dict]]:
    """Returns (blocking, possible). `changed` limits the check to edited values."""
    changed = set(keys) if changed is None else changed
    blocking: dict[int, dict] = {}
    possible: dict[int, dict] = {}

    def search(conditions, reason: str, bucket: dict) -> None:
        query = select(Lead).where(*conditions)
        if exclude_id:
            query = query.where(Lead.id != exclude_id)
        for lead in db.scalars(query.limit(5)):
            entry = bucket.setdefault(lead.id, {
                "id": lead.id, "business_name": lead.business_name, "city": lead.city,
                "archived": lead.archived_at is not None, "reasons": [],
            })
            if reason not in entry["reasons"]:
                entry["reasons"].append(reason)

    # A number may be saved as "phone" on one record and "WhatsApp" on another.
    for field, label in (("phone_key", "phone number"), ("whatsapp_key", "WhatsApp number")):
        if field in changed and keys[field]:
            search([or_(Lead.phone_key == keys[field], Lead.whatsapp_key == keys[field])], label, blocking)
    if "email_key" in changed and keys["email_key"]:
        search([Lead.email_key == keys["email_key"]], "email address", blocking)
    if "website_key" in changed and keys["website_key"]:
        search([Lead.website_key == keys["website_key"]], "website", possible)
    if {"name_key", "city_key"} & changed and keys["name_key"] and keys["city_key"]:
        search([Lead.name_key == keys["name_key"], Lead.city_key == keys["city_key"]],
               "business name and city", possible)
    return list(blocking.values()), [v for k, v in possible.items() if k not in blocking]


def _apply_consent(lead: Lead, previous: str | None) -> None:
    if lead.consent_status == ConsentStatus.OPTED_IN:
        if not lead.consent_source:
            raise HTTPException(422, "Record how this contact opted in (consent source)")
        if previous != ConsentStatus.OPTED_IN:
            lead.consent_at = now()
    elif lead.consent_status == ConsentStatus.UNKNOWN:
        lead.consent_at = None
    elif previous != lead.consent_status:
        lead.consent_at = now()  # when they opted out


def create(db: Session, data: LeadCreate, user_id: int, log_activity: bool = True) -> Lead:
    values = data.model_dump(exclude={"allow_possible_duplicate", "next_follow_up_date"})
    keys = keys_for(values)
    lock_for_duplicates(db)
    blocking, possible = find_duplicates(db, keys)
    if blocking:
        raise DuplicateLead(blocking, blocking=True)
    if possible and not data.allow_possible_duplicate:
        raise DuplicateLead(possible, blocking=False)
    lead = Lead(**values, **keys)
    _apply_consent(lead, None)
    pipeline.apply_status(db, lead)
    db.add(lead)
    db.flush()
    if data.next_follow_up_date:
        followups.schedule(db, lead, data.next_follow_up_date, "", user_id)
    if log_activity:
        activity.log(db, user_id, "lead_created", f"Added lead {lead.business_name}", lead.id)
    return lead


def update(db: Session, lead: Lead, data: LeadUpdate, user_id: int) -> Lead:
    sent = data.model_dump(exclude_unset=True)
    allow = sent.pop("allow_possible_duplicate", False)
    next_date: date | None = sent.pop("next_follow_up_date", None)
    changes = {k: v for k, v in sent.items() if getattr(lead, k) != v}

    merged = {k: changes.get(k, getattr(lead, k)) for k in
              ("phone", "whatsapp", "email", "website_url", "business_name", "city")}
    keys = keys_for(merged)
    changed_keys = {k for k, v in keys.items() if getattr(lead, k) != v}
    if changed_keys:
        lock_for_duplicates(db)
        blocking, possible = find_duplicates(db, keys, exclude_id=lead.id, changed=changed_keys)
        if blocking:
            raise DuplicateLead(blocking, blocking=True)
        if possible and not allow:
            raise DuplicateLead(possible, blocking=False)

    old_status, old_consent = lead.status, lead.consent_status
    for field, value in {**changes, **keys}.items():
        setattr(lead, field, value)
    if {"consent_status", "consent_source"} & set(changes):
        _apply_consent(lead, old_consent)
    if lead.status != old_status:
        pipeline.apply_status(db, lead)
        activity.log(db, user_id, "lead_status_changed",
                     f"{lead.business_name}: {old_status.replace('_', ' ')} → {lead.status.replace('_', ' ')}",
                     lead.id)
    if set(changes) - {"status"}:
        activity.log(db, user_id, "lead_updated", f"Updated {lead.business_name}", lead.id)
    if next_date and next_date != lead.next_follow_up_date:
        followups.set_next_date(db, lead, next_date, user_id)
    db.flush()
    return lead


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def filtered(search: str = "", industry: str = "", state: str = "", city: str = "",
             website_status: str = "", status: str = "", archived: bool = False) -> Select:
    query = select(Lead).where(Lead.archived_at.is_not(None) if archived else Lead.archived_at.is_(None))
    if search.strip():
        term = f"%{_escape_like(search.strip())}%"
        columns = (Lead.business_name, Lead.contact_person, Lead.email, Lead.phone, Lead.whatsapp,
                   Lead.city, Lead.industry, Lead.website_url)
        conditions = [c.ilike(term, escape="\\") for c in columns]
        number = phone_key(search)
        if number:  # find "0803..." even if it was saved as "+234 803..."
            conditions += [Lead.phone_key == number, Lead.whatsapp_key == number]
        query = query.where(or_(*conditions))
    for column, value in ((Lead.industry, industry), (Lead.state, state), (Lead.city, city)):
        if value:
            query = query.where(func.lower(column) == value.lower())
    if website_status:
        query = query.where(Lead.website_status == website_status)
    if status:
        query = query.where(Lead.status == status)
    return query


def ordered(query: Select, sort: str, direction: str) -> Select:
    column = SORTS.get(sort, Lead.created_at)
    order = column.asc() if direction == "asc" else column.desc()
    return query.order_by(order.nulls_last(), Lead.id.desc())
