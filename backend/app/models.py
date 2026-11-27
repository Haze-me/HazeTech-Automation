"""Database tables. Allowed values are enforced by the database with CHECK constraints."""
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import (
    JSON, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, Text,
    func, select, text,
)
from sqlalchemy.orm import Mapped, column_property, mapped_column, relationship

from .database import Base


class WebsiteStatus(StrEnum):
    HAS_WEBSITE = "has_website"
    NO_WEBSITE = "no_website"
    NEEDS_IMPROVEMENT = "needs_improvement"
    NOT_VERIFIED = "not_verified"


class LeadStatus(StrEnum):
    NEW = "new"
    QUALIFIED = "qualified"
    CONTACTED = "contacted"
    REPLIED = "replied"
    INTERESTED = "interested"
    PROPOSAL_SENT = "proposal_sent"
    NEGOTIATING = "negotiating"
    CONVERTED = "converted"
    NOT_INTERESTED = "not_interested"
    FOLLOW_UP_REQUIRED = "follow_up_required"


class ConsentStatus(StrEnum):
    UNKNOWN = "unknown"
    OPTED_IN = "opted_in"
    OPTED_OUT = "opted_out"


class OutreachStatus(StrEnum):
    DRAFT = "draft"
    # Recorded by the user. The app never claims a message was delivered.
    SENT_MANUALLY = "sent_manually"


class Channel(StrEnum):
    WHATSAPP_MANUAL = "whatsapp_manual"
    PHONE_CALL = "phone_call"
    EMAIL = "email"
    IN_PERSON = "in_person"
    OTHER = "other"


class ResponseStatus(StrEnum):
    AWAITING = "awaiting"
    REPLIED = "replied"
    NO_RESPONSE = "no_response"


class FollowUpStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ConversationStatus(StrEnum):
    OPEN = "open"
    PENDING = "pending"
    CLOSED = "closed"


class Direction(StrEnum):
    INBOUND = "inbound"
    OUTBOUND = "outbound"


def one_of(column: str, enum: type[StrEnum]) -> CheckConstraint:
    values = ", ".join(f"'{v.value}'" for v in enum)
    return CheckConstraint(f"{column} IN ({values})", name=f"{column}_valid")


class Timestamps:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class User(Timestamps, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Raising this number signs out every existing session.
    token_version: Mapped[int] = mapped_column(Integer, default=0)
    preferences: Mapped[dict] = mapped_column(JSON, default=dict)


class FollowUp(Timestamps, Base):
    __tablename__ = "follow_ups"
    __table_args__ = (
        one_of("status", FollowUpStatus),
        CheckConstraint("(status = 'completed') = (completed_at IS NOT NULL)", name="completed_at_matches"),
        Index("ix_follow_ups_status_due_date", "status", "due_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), index=True)
    due_date: Mapped[date] = mapped_column(Date)
    notes: Mapped[str] = mapped_column(Text, default="")
    outcome: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default=FollowUpStatus.PENDING)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    lead: Mapped["Lead"] = relationship(back_populates="follow_ups")


class Lead(Timestamps, Base):
    __tablename__ = "leads"
    __table_args__ = (
        one_of("website_status", WebsiteStatus),
        one_of("status", LeadStatus),
        one_of("consent_status", ConsentStatus),
        CheckConstraint("length(trim(business_name)) > 0", name="business_name_not_blank"),
        Index("ix_leads_name_city", "name_key", "city_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    business_name: Mapped[str] = mapped_column(String(200))
    industry: Mapped[str] = mapped_column(String(100), default="", index=True)
    contact_person: Mapped[str] = mapped_column(String(120), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    whatsapp: Mapped[str] = mapped_column(String(40), default="")
    email: Mapped[str] = mapped_column(String(254), default="")
    city: Mapped[str] = mapped_column(String(100), default="", index=True)
    state: Mapped[str] = mapped_column(String(100), default="", index=True)
    address: Mapped[str] = mapped_column(String(500), default="")
    website_url: Mapped[str] = mapped_column(String(500), default="")
    social_url: Mapped[str] = mapped_column(String(500), default="")
    source: Mapped[str] = mapped_column(String(100), default="")
    website_status: Mapped[str] = mapped_column(String(30), default=WebsiteStatus.NOT_VERIFIED, index=True)
    status: Mapped[str] = mapped_column(String(30), default=LeadStatus.NEW, index=True)
    notes: Mapped[str] = mapped_column(Text, default="")

    consent_status: Mapped[str] = mapped_column(String(20), default=ConsentStatus.UNKNOWN)
    consent_source: Mapped[str] = mapped_column(String(200), default="")
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    do_not_contact: Mapped[bool] = mapped_column(Boolean, default=False)

    # Normalised copies used for duplicate detection. NULL means "no value".
    phone_key: Mapped[str | None] = mapped_column(String(20), unique=True)
    whatsapp_key: Mapped[str | None] = mapped_column(String(20), unique=True)
    email_key: Mapped[str | None] = mapped_column(String(254), unique=True)
    website_key: Mapped[str | None] = mapped_column(String(500), index=True)
    name_key: Mapped[str] = mapped_column(String(200))
    city_key: Mapped[str] = mapped_column(String(100), default="")

    # First time the lead reached each stage. Analytics are calculated from these.
    contacted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    interested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    proposal_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    converted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_contacted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)

    # follow_ups is the only place follow-up dates are stored; this is read from it.
    next_follow_up_date: Mapped[date | None] = column_property(
        select(func.min(FollowUp.due_date))
        .where(FollowUp.lead_id == id, FollowUp.status == text("'pending'"))
        .correlate_except(FollowUp)
        .scalar_subquery()
    )

    follow_ups: Mapped[list[FollowUp]] = relationship(
        back_populates="lead", cascade="all, delete-orphan", passive_deletes=True
    )
    outreach: Mapped[list["OutreachMessage"]] = relationship(
        back_populates="lead", cascade="all, delete-orphan", passive_deletes=True
    )


class OutreachMessage(Timestamps, Base):
    __tablename__ = "outreach_messages"
    __table_args__ = (
        one_of("status", OutreachStatus),
        one_of("channel", Channel),
        CheckConstraint(
            "response_status IS NULL OR response_status IN ('awaiting', 'replied', 'no_response')",
            name="response_status_valid",
        ),
        CheckConstraint("(status = 'draft') = (sent_at IS NULL)", name="sent_at_matches"),
        CheckConstraint("(status = 'draft') = (response_status IS NULL)", name="response_matches"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), index=True)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    channel: Mapped[str] = mapped_column(String(30), default=Channel.WHATSAPP_MANUAL)
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default=OutreachStatus.DRAFT, index=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    response_status: Mapped[str | None] = mapped_column(String(20))
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    response_notes: Mapped[str] = mapped_column(Text, default="")
    # Filled by the official WhatsApp integration later. Empty until then.
    provider_message_id: Mapped[str | None] = mapped_column(String(200), unique=True)
    delivery_status: Mapped[str | None] = mapped_column(String(30))

    lead: Mapped[Lead] = relationship(back_populates="outreach")


class Conversation(Timestamps, Base):
    __tablename__ = "conversations"
    __table_args__ = (one_of("status", ConversationStatus),)

    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int | None] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), index=True)
    contact_name: Mapped[str] = mapped_column(String(200), default="")
    phone: Mapped[str] = mapped_column(String(20), unique=True)
    status: Mapped[str] = mapped_column(String(20), default=ConversationStatus.OPEN, index=True)
    unread_count: Mapped[int] = mapped_column(Integer, default=0)
    last_message_preview: Mapped[str] = mapped_column(String(200), default="")
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)

    messages: Mapped[list["ConversationMessage"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", passive_deletes=True,
        order_by="ConversationMessage.sent_at, ConversationMessage.id",
    )


class ConversationMessage(Timestamps, Base):
    __tablename__ = "conversation_messages"
    __table_args__ = (one_of("direction", Direction),)

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    direction: Mapped[str] = mapped_column(String(10))
    body: Mapped[str] = mapped_column(Text)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    provider_message_id: Mapped[str] = mapped_column(String(200), unique=True)
    delivery_status: Mapped[str | None] = mapped_column(String(30))

    conversation: Mapped[Conversation] = relationship(back_populates="messages")


class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    lead_id: Mapped[int | None] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(50))
    description: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class BusinessSettings(Timestamps, Base):
    """Exactly one row (id = 1)."""
    __tablename__ = "business_settings"
    __table_args__ = (CheckConstraint("id = 1", name="single_row"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    business_name: Mapped[str] = mapped_column(String(200), default="HazeTech")
    email: Mapped[str] = mapped_column(String(254), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    website: Mapped[str] = mapped_column(String(500), default="https://hazetech.online")
    address: Mapped[str] = mapped_column(String(500), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    sender_name: Mapped[str] = mapped_column(String(120), default="")
    message_template: Mapped[str] = mapped_column(Text, default="")
