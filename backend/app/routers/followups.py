from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session, joinedload

from ..deps import DB, CurrentUser, current_user
from ..models import FollowUp, FollowUpStatus, Lead, OutreachMessage, OutreachStatus
from ..schemas import CompleteIn, FollowUpIn, FollowUpList, FollowUpOut, FollowUpUpdate
from ..services import activity, followups
from ..services.timeutils import today
from .leads import get_lead

router = APIRouter(prefix="/follow-ups", tags=["Follow-ups"], dependencies=[Depends(current_user)])

Bucket = Literal["overdue", "today", "upcoming", "completed", "pending"]
CHANNEL_NAMES = {"whatsapp_manual": "WhatsApp", "phone_call": "Phone call", "email": "Email",
                 "in_person": "In person", "other": "Other"}


def _conditions(bucket: str) -> list:
    pending = FollowUp.status == FollowUpStatus.PENDING
    return {
        "overdue": [pending, FollowUp.due_date < today()],
        "today": [pending, FollowUp.due_date == today()],
        "upcoming": [pending, FollowUp.due_date > today()],
        "pending": [pending],
        "completed": [FollowUp.status == FollowUpStatus.COMPLETED],
    }[bucket]


def _previous_interactions(db: Session, lead_ids: set[int]) -> dict:
    """The latest recorded outreach or completed follow-up for each lead."""
    latest: dict[int, tuple] = {}

    def keep(lead_id, when, summary):
        if lead_id not in latest or when > latest[lead_id][0]:
            latest[lead_id] = (when, summary)

    for m in db.scalars(
        select(OutreachMessage)
        .where(OutreachMessage.lead_id.in_(lead_ids), OutreachMessage.status == OutreachStatus.SENT_MANUALLY)
        .ext(distinct_on(OutreachMessage.lead_id))
        .order_by(OutreachMessage.lead_id, OutreachMessage.sent_at.desc())
    ):
        keep(m.lead_id, m.sent_at, f"{CHANNEL_NAMES[m.channel]}: {m.body[:160]}")
    for f in db.scalars(
        select(FollowUp)
        .where(FollowUp.lead_id.in_(lead_ids), FollowUp.status == FollowUpStatus.COMPLETED)
        .ext(distinct_on(FollowUp.lead_id))
        .order_by(FollowUp.lead_id, FollowUp.completed_at.desc())
    ):
        keep(f.lead_id, f.completed_at, f"Follow-up: {(f.outcome or f.notes or 'completed')[:160]}")
    return latest


def _out(item: FollowUp, previous: dict) -> FollowUpOut:
    result = FollowUpOut.model_validate(item)
    if item.lead_id in previous:
        result.previous_interaction_at, result.previous_interaction = previous[item.lead_id]
    return result


def _get(db: Session, item_id: int) -> FollowUp:
    item = db.scalar(select(FollowUp).where(FollowUp.id == item_id).with_for_update())
    if not item:
        raise HTTPException(404, "Follow-up not found")
    return item


def _saved(db: Session, item: FollowUp) -> FollowUpOut:
    db.commit()
    db.refresh(item)
    return _out(item, _previous_interactions(db, {item.lead_id}))


@router.get("", response_model=FollowUpList)
def list_follow_ups(db: DB, bucket: Bucket = "pending", lead_id: int | None = None,
                    page: Annotated[int, Query(ge=1)] = 1,
                    page_size: Annotated[int, Query(ge=1, le=100)] = 20):
    scope = [Lead.archived_at.is_(None)]
    if lead_id:
        scope.append(FollowUp.lead_id == lead_id)

    def count(name):
        return db.scalar(select(func.count(FollowUp.id)).join(Lead).where(*scope, *_conditions(name)))

    counts = {name: count(name) for name in ("overdue", "today", "upcoming", "completed", "pending")}
    order = (FollowUp.completed_at.desc(),) if bucket == "completed" else (FollowUp.due_date, FollowUp.id)
    items = db.scalars(
        select(FollowUp).join(Lead).options(joinedload(FollowUp.lead))
        .where(*scope, *_conditions(bucket)).order_by(*order)
        .offset((page - 1) * page_size).limit(page_size)
    ).all()
    previous = _previous_interactions(db, {i.lead_id for i in items}) if items else {}
    return {"items": [_out(i, previous) for i in items], "counts": counts, "total": counts[bucket],
            "page": page, "page_size": page_size, "today": today()}


@router.post("", response_model=FollowUpOut, status_code=201)
def create_follow_up(data: FollowUpIn, db: DB, user: CurrentUser):
    lead = get_lead(db, data.lead_id)
    if lead.archived_at:
        raise HTTPException(409, "This lead is archived. Restore it first")
    return _saved(db, followups.schedule(db, lead, data.due_date, data.notes, user.id))


@router.patch("/{item_id}", response_model=FollowUpOut)
def edit_follow_up(item_id: int, data: FollowUpUpdate, db: DB, user: CurrentUser):
    item = _get(db, item_id)
    followups.require_pending(item)
    if data.notes is not None:
        item.notes = data.notes
    if data.due_date and data.due_date != item.due_date:
        followups.reschedule(db, item, data.due_date, user.id)
    return _saved(db, item)


@router.post("/{item_id}/complete", response_model=FollowUpOut)
def complete_follow_up(item_id: int, data: CompleteIn, db: DB, user: CurrentUser):
    item = _get(db, item_id)
    followups.complete(db, item, data.outcome, user.id)
    if data.next_due_date:
        followups.schedule(db, item.lead, data.next_due_date, data.next_notes, user.id)
    return _saved(db, item)


@router.post("/{item_id}/cancel", response_model=FollowUpOut)
def cancel_follow_up(item_id: int, db: DB, user: CurrentUser):
    item = _get(db, item_id)
    followups.require_pending(item)
    item.status = FollowUpStatus.CANCELLED
    activity.log(db, user.id, "followup_cancelled",
                 f"Cancelled a follow-up with {item.lead.business_name}", item.lead_id)
    return _saved(db, item)
