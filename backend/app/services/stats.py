"""Every number shown on the Dashboard and Analytics pages. Archived leads are excluded."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import FollowUp, FollowUpStatus, Lead, LeadStatus, OutreachMessage, OutreachStatus
from .timeutils import APP_TZ_NAME, last_months, today


def totals(db: Session) -> dict:
    row = db.execute(
        select(
            func.count(Lead.id).label("total"),
            func.count(Lead.id).filter(Lead.status == LeadStatus.NEW).label("new"),
            func.count(Lead.contacted_at).label("contacted"),
            func.count(Lead.replied_at).label("replied"),
            func.count(Lead.interested_at).label("interested"),
            func.count(Lead.proposal_sent_at).label("proposals"),
            func.count(Lead.converted_at).label("converted"),
        ).where(Lead.archived_at.is_(None))
    ).one()
    return dict(row._mapping)


def rate(part: int, whole: int) -> float:
    return round(100 * part / whole, 1) if whole else 0.0


def followups_due(db: Session) -> int:
    return db.scalar(
        select(func.count(FollowUp.id)).join(Lead)
        .where(FollowUp.status == FollowUpStatus.PENDING, FollowUp.due_date <= today(),
               Lead.archived_at.is_(None))
    )


def _per_month(db: Session, column, *conditions, join_lead: bool = False) -> dict[str, int]:
    month = func.to_char(func.timezone(APP_TZ_NAME, column), "YYYY-MM").label("month")
    query = select(month, func.count())
    if join_lead:
        query = query.join(Lead, OutreachMessage.lead_id == Lead.id)
    query = query.where(column.is_not(None), Lead.archived_at.is_(None), *conditions).group_by(month)
    return dict(db.execute(query).all())


def acquisition(db: Session, months: int) -> list[dict]:
    added = _per_month(db, Lead.created_at)
    converted = _per_month(db, Lead.converted_at)
    return [{"month": m, "added": added.get(m, 0), "converted": converted.get(m, 0)}
            for m in last_months(months)]


def outreach_performance(db: Session, months: int) -> list[dict]:
    sent = _per_month(db, OutreachMessage.sent_at,
                      OutreachMessage.status == OutreachStatus.SENT_MANUALLY, join_lead=True)
    replies = _per_month(db, OutreachMessage.replied_at, join_lead=True)
    return [{"month": m, "recorded": sent.get(m, 0), "replies": replies.get(m, 0)}
            for m in last_months(months)]


def breakdown(db: Session, column, limit: int = 8) -> list[dict]:
    label = func.coalesce(func.nullif(func.initcap(func.lower(column)), ""), "Not specified")
    rows = db.execute(
        select(label.label("name"), func.count(Lead.id).label("count"))
        .where(Lead.archived_at.is_(None))
        .group_by(label).order_by(func.count(Lead.id).desc(), label)
    ).all()
    result = [{"name": r.name, "count": r.count} for r in rows[:limit]]
    rest = sum(r.count for r in rows[limit:])
    if rest:
        result.append({"name": "All others", "count": rest})
    return result
