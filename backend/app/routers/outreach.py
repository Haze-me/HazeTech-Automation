from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from ..deps import DB, CurrentUser, current_user
from ..models import OutreachMessage, OutreachStatus
from ..schemas import DraftIn, DraftUpdate, MarkSentIn, OutreachOut, OutreachPage, ResponseIn
from ..services import activity, outreach
from .leads import get_lead
from .settings import get_business

router = APIRouter(prefix="/outreach", tags=["Outreach"], dependencies=[Depends(current_user)])


def get_message(db: Session, message_id: int) -> OutreachMessage:
    # The row is locked so two clicks cannot record the same message twice.
    message = db.scalar(select(OutreachMessage).where(OutreachMessage.id == message_id).with_for_update())
    if not message:
        raise HTTPException(404, "Message not found")
    return message


def _saved(db: Session, message: OutreachMessage) -> OutreachMessage:
    db.commit()
    db.refresh(message)
    return message


@router.get("", response_model=OutreachPage)
def list_messages(db: DB, lead_id: int | None = None,
                  status: OutreachStatus | Literal[""] = "",
                  page: Annotated[int, Query(ge=1)] = 1,
                  page_size: Annotated[int, Query(ge=1, le=100)] = 20):
    conditions = []
    if lead_id:
        conditions.append(OutreachMessage.lead_id == lead_id)
    if status:
        conditions.append(OutreachMessage.status == status)
    total = db.scalar(select(func.count(OutreachMessage.id)).where(*conditions))
    items = db.scalars(
        select(OutreachMessage).options(joinedload(OutreachMessage.lead)).where(*conditions)
        .order_by(func.coalesce(OutreachMessage.sent_at, OutreachMessage.updated_at).desc(),
                  OutreachMessage.id.desc())
        .offset((page - 1) * page_size).limit(page_size)
    )
    return {"items": items.all(), "total": total, "page": page, "page_size": page_size}


@router.get("/suggestion/{lead_id}")
def suggestion(lead_id: int, db: DB, kind: Literal["auto", "saved"] = "auto"):
    """A starting message filled from the lead's details (a template, not AI)."""
    business = get_business(db)
    return {"body": outreach.suggest(get_lead(db, lead_id), business, kind),
            "has_saved_template": bool(business.message_template)}


@router.post("", response_model=OutreachOut, status_code=201)
def save_draft(data: DraftIn, db: DB, user: CurrentUser):
    lead = get_lead(db, data.lead_id)
    if lead.archived_at:
        raise HTTPException(409, "This lead is archived. Restore it first")
    message = OutreachMessage(**data.model_dump(), created_by_id=user.id)
    db.add(message)
    activity.log(db, user.id, "draft_saved", f"Saved a draft for {lead.business_name}", lead.id)
    return _saved(db, message)


@router.patch("/{message_id}", response_model=OutreachOut)
def edit_draft(message_id: int, data: DraftUpdate, db: DB):
    message = get_message(db, message_id)
    outreach.require_draft(message)
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(message, field, value)
    return _saved(db, message)


@router.delete("/{message_id}", status_code=204)
def delete_draft(message_id: int, db: DB):
    message = get_message(db, message_id)
    outreach.require_draft(message)  # sent history is never deleted here
    db.delete(message)
    db.commit()


@router.get("/{message_id}/whatsapp-link")
def whatsapp_link(message_id: int, db: DB):
    return outreach.whatsapp_link(get_message(db, message_id))


@router.post("/{message_id}/mark-sent", response_model=OutreachOut)
def mark_sent(message_id: int, data: MarkSentIn, db: DB, user: CurrentUser):
    """The user states that they sent it themselves. Delivery is not verified."""
    message = get_message(db, message_id)
    outreach.mark_sent(db, message, data.sent_at, user.id)
    return _saved(db, message)


@router.put("/{message_id}/response", response_model=OutreachOut)
def record_response(message_id: int, data: ResponseIn, db: DB, user: CurrentUser):
    message = get_message(db, message_id)
    outreach.set_response(db, message, data.response_status, data.response_notes, user.id)
    return _saved(db, message)
