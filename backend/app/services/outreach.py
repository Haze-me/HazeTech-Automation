"""Message preparation and honest outreach logging.

Nothing here sends a message or claims one was delivered.
"""
from datetime import datetime, timedelta
from urllib.parse import quote

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (
    BusinessSettings, Channel, ConsentStatus, Lead, LeadStatus, OutreachMessage,
    OutreachStatus, ResponseStatus, WebsiteStatus,
)
from . import activity, pipeline
from .timeutils import now

OPENINGS = {
    WebsiteStatus.NO_WEBSITE:
        "I couldn't find a dedicated website for {business_name}, and wanted to ask whether you've considered one.",
    WebsiteStatus.NEEDS_IMPROVEMENT:
        "I had a look at {business_name}'s website and have a few ideas that could improve it.",
    WebsiteStatus.HAS_WEBSITE:
        "I came across {business_name} and wanted to ask whether you need any help with your website.",
    WebsiteStatus.NOT_VERIFIED:
        "I came across {business_name} and wanted to ask whether you need help with a business website.",
}
PLACEHOLDERS = ("greeting_name", "contact_person", "business_name", "industry", "city",
                "sender_name", "my_business")


def render(template: str, lead: Lead, business: BusinessSettings) -> str:
    values = {
        "greeting_name": lead.contact_person or "there",
        "contact_person": lead.contact_person,
        "business_name": lead.business_name,
        "industry": lead.industry,
        "city": lead.city,
        "sender_name": business.sender_name,
        "my_business": business.business_name,
    }
    # Plain replacement: unknown {words} are left as typed instead of raising.
    for key in PLACEHOLDERS:
        template = template.replace("{" + key + "}", values[key])
    return template.strip()


def suggest(lead: Lead, business: BusinessSettings, kind: str) -> str:
    if kind == "saved" and business.message_template:
        return render(business.message_template, lead, business)
    sender = "{sender_name} from {my_business}" if business.sender_name else "the team at {my_business}"
    template = (f"Hello {{greeting_name}},\n\nThis is {sender}. {OPENINGS[WebsiteStatus(lead.website_status)]}"
                "\n\nWould you be open to a short chat? If you'd rather not hear from us, just let me know.")
    return render(template, lead, business)


def require_contactable(lead: Lead) -> None:
    if lead.archived_at:
        raise HTTPException(409, "This lead is archived. Restore it first")
    if lead.do_not_contact:
        raise HTTPException(409, "This lead is marked 'Do not contact'")
    if lead.consent_status == ConsentStatus.OPTED_OUT:
        raise HTTPException(409, "This contact has opted out")


def require_draft(message: OutreachMessage) -> None:
    if message.status != OutreachStatus.DRAFT:
        raise HTTPException(409, "This message is already recorded as sent and cannot be changed")


def whatsapp_link(message: OutreachMessage) -> dict:
    """Official click-to-chat link. The user still has to press send in WhatsApp."""
    require_draft(message)
    require_contactable(message.lead)
    if message.channel != Channel.WHATSAPP_MANUAL:
        raise HTTPException(409, "This draft is not a WhatsApp message")
    number, used = message.lead.whatsapp_key, "WhatsApp number"
    if not number:
        number, used = message.lead.phone_key, "phone number"
    if not number:
        raise HTTPException(409, "This lead has no WhatsApp or phone number")
    return {"url": f"https://wa.me/{number}?text={quote(message.body, safe='')}",
            "number": number, "number_source": used}


def mark_sent(db: Session, message: OutreachMessage, sent_at: datetime | None, user_id: int) -> None:
    require_draft(message)
    lead = message.lead
    require_contactable(lead)
    sent_at = sent_at or now()
    if sent_at.tzinfo is None:
        raise HTTPException(422, "sent_at must include a timezone")
    if sent_at > now() + timedelta(minutes=5):
        raise HTTPException(422, "The sent time cannot be in the future")
    message.status = OutreachStatus.SENT_MANUALLY
    message.sent_at = sent_at
    message.response_status = ResponseStatus.AWAITING
    if lead.last_contacted_at is None or sent_at > lead.last_contacted_at:
        lead.last_contacted_at = sent_at
    if lead.contacted_at is None or sent_at < lead.contacted_at:
        lead.contacted_at = sent_at
    if lead.status in (LeadStatus.NEW, LeadStatus.QUALIFIED):
        lead.status = LeadStatus.CONTACTED
    activity.log(db, user_id, "outreach_recorded",
                 f"Recorded {message.channel.replace('_', ' ')} outreach to {lead.business_name}", lead.id)


def set_response(db: Session, message: OutreachMessage, status: ResponseStatus, notes: str, user_id: int) -> None:
    if message.status == OutreachStatus.DRAFT:
        raise HTTPException(409, "A draft cannot have a response")
    previous = message.response_status
    message.response_status, message.response_notes = status, notes
    lead = message.lead
    if status == ResponseStatus.REPLIED:
        if previous != ResponseStatus.REPLIED:
            message.replied_at = now()
            lead.replied_at = lead.replied_at or message.replied_at
            if lead.status in (LeadStatus.NEW, LeadStatus.QUALIFIED, LeadStatus.CONTACTED,
                               LeadStatus.FOLLOW_UP_REQUIRED):
                lead.status = LeadStatus.REPLIED
            activity.log(db, user_id, "reply_recorded", f"{lead.business_name} replied", lead.id)
    elif previous == ResponseStatus.REPLIED:  # correcting a mistake
        message.replied_at = None
        db.flush()
        other = db.scalar(
            select(OutreachMessage.replied_at)
            .where(OutreachMessage.lead_id == lead.id,
                   OutreachMessage.response_status == ResponseStatus.REPLIED)
            .order_by(OutreachMessage.replied_at).limit(1)
        )
        if other is None and lead.status in (LeadStatus.REPLIED, LeadStatus.CONTACTED):
            lead.status = LeadStatus.CONTACTED
            lead.replied_at = None
            pipeline.apply_status(db, lead)
        elif other is not None:
            lead.replied_at = other
