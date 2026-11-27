"""Lead stages. Analytics rely on *when a lead first reached* each stage.

Moving a lead forward records the stages it passed. Moving it backwards is treated as
correcting a mistake, so later stages are removed (recorded outreach is never undone).
Side statuses (not interested, follow-up required) leave the history alone.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Lead, LeadStatus as S, OutreachMessage, ResponseStatus
from .timeutils import now

LADDER = [S.NEW, S.QUALIFIED, S.CONTACTED, S.REPLIED, S.INTERESTED, S.PROPOSAL_SENT, S.NEGOTIATING, S.CONVERTED]
RANK = {status: i for i, status in enumerate(LADDER)}
MILESTONES = {
    "contacted_at": S.CONTACTED,
    "replied_at": S.REPLIED,
    "interested_at": S.INTERESTED,
    "proposal_sent_at": S.PROPOSAL_SENT,
    "converted_at": S.CONVERTED,
}


def apply_status(db: Session, lead: Lead) -> None:
    rank = RANK.get(S(lead.status))
    if rank is None:
        return
    has_reply = lead.id is not None and db.scalar(
        select(OutreachMessage.id)
        .where(OutreachMessage.lead_id == lead.id, OutreachMessage.response_status == ResponseStatus.REPLIED)
        .limit(1)
    ) is not None
    for field, stage in MILESTONES.items():
        if rank >= RANK[stage]:
            # A client can convert without ever receiving a formal proposal.
            if field == "proposal_sent_at" and lead.status == S.CONVERTED:
                continue
            if getattr(lead, field) is None:
                setattr(lead, field, now())
        else:
            proven = (field == "contacted_at" and (lead.last_contacted_at or has_reply)) or (
                field == "replied_at" and has_reply
            )
            if not proven:
                setattr(lead, field, None)
