from datetime import date

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import FollowUp, FollowUpStatus, Lead
from . import activity
from .timeutils import now, today


def check_date(due: date) -> None:
    if due < today():
        raise HTTPException(422, "Follow-up date cannot be in the past")


def schedule(db: Session, lead: Lead, due: date, notes: str, user_id: int) -> FollowUp:
    check_date(due)
    item = FollowUp(lead_id=lead.id, due_date=due, notes=notes)
    db.add(item)
    activity.log(db, user_id, "followup_scheduled",
                 f"Follow-up scheduled with {lead.business_name} for {due:%d %b %Y}", lead.id)
    return item


def set_next_date(db: Session, lead: Lead, due: date, user_id: int) -> None:
    """Used by the lead form: move the earliest pending follow-up, or create one."""
    pending = db.scalar(
        select(FollowUp)
        .where(FollowUp.lead_id == lead.id, FollowUp.status == FollowUpStatus.PENDING)
        .order_by(FollowUp.due_date, FollowUp.id)
        .limit(1)
    )
    if pending is None:
        schedule(db, lead, due, "", user_id)
    elif pending.due_date != due:
        reschedule(db, pending, due, user_id)


def reschedule(db: Session, item: FollowUp, due: date, user_id: int) -> None:
    check_date(due)
    item.due_date = due
    activity.log(db, user_id, "followup_rescheduled",
                 f"Follow-up with {item.lead.business_name if item.lead else 'lead'} moved to {due:%d %b %Y}",
                 item.lead_id)


def require_pending(item: FollowUp) -> None:
    if item.status != FollowUpStatus.PENDING:
        raise HTTPException(409, f"This follow-up is already {item.status}")


def complete(db: Session, item: FollowUp, outcome: str, user_id: int) -> None:
    require_pending(item)
    item.status, item.outcome, item.completed_at = FollowUpStatus.COMPLETED, outcome, now()
    activity.log(db, user_id, "followup_completed",
                 f"Follow-up completed with {item.lead.business_name}", item.lead_id)
