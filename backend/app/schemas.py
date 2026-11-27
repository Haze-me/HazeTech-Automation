"""Request and response shapes. All input is validated here before it reaches the database."""
from datetime import date, datetime
from typing import Annotated
from urllib.parse import urlsplit

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints, TypeAdapter

from .models import (
    Channel, ConsentStatus, ConversationStatus, LeadStatus, ResponseStatus, WebsiteStatus,
)
from .security import MIN_PASSWORD_LENGTH
from .services.normalize import phone_key

_email = TypeAdapter(EmailStr)


def Text_(max_length: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, max_length=max_length)]


def Required(max_length: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)]


def _optional_email(value: str) -> str:
    if not value:
        return ""
    try:
        return _email.validate_python(value).lower()
    except ValueError:
        raise ValueError("Enter a valid email address") from None


def _optional_phone(value: str) -> str:
    if value and not phone_key(value):
        raise ValueError("Enter a valid phone number, e.g. 0803 123 4567 or +234 803 123 4567")
    return value


def _optional_url(value: str) -> str:
    """Only web links are stored, so a saved value can never run script when clicked."""
    if not value:
        return ""
    if "://" not in value:
        value = f"https://{value}"
    try:
        parts = urlsplit(value)
        host = parts.hostname or ""
    except ValueError:
        raise ValueError("Enter a valid web address") from None
    if parts.scheme not in ("http", "https") or "." not in host or any(c.isspace() for c in value):
        raise ValueError("Enter a valid web address starting with http:// or https://")
    return value


OptionalEmail = Annotated[Text_(254), AfterValidator(_optional_email)]
OptionalPhone = Annotated[Text_(40), AfterValidator(_optional_phone)]
OptionalUrl = Annotated[Text_(500), AfterValidator(_optional_url)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- auth -------------------------------------------------------------
class LoginIn(Input):
    email: Required(254)
    password: Annotated[str, Field(min_length=1, max_length=200)]


class UserOut(Output):
    id: int
    email: str
    full_name: str
    preferences: dict


class ProfileIn(Input):
    full_name: Required(120)
    email: Annotated[Required(254), AfterValidator(_optional_email)]
    current_password: str = ""


class PasswordIn(Input):
    current_password: Annotated[str, Field(min_length=1, max_length=200)]
    new_password: Annotated[str, Field(min_length=MIN_PASSWORD_LENGTH, max_length=200)]


class PreferencesIn(Input):
    theme: str = Field("system", pattern="^(light|dark|system)$")
    page_size: int = Field(20, ge=10, le=100)


# ---- leads ------------------------------------------------------------
class LeadFields(Input):
    business_name: Required(200)
    industry: Text_(100) = ""
    contact_person: Text_(120) = ""
    phone: OptionalPhone = ""
    whatsapp: OptionalPhone = ""
    email: OptionalEmail = ""
    city: Text_(100) = ""
    state: Text_(100) = ""
    address: Text_(500) = ""
    website_url: OptionalUrl = ""
    social_url: OptionalUrl = ""
    source: Text_(100) = ""
    website_status: WebsiteStatus = WebsiteStatus.NOT_VERIFIED
    status: LeadStatus = LeadStatus.NEW
    notes: Text_(5000) = ""
    consent_status: ConsentStatus = ConsentStatus.UNKNOWN
    consent_source: Text_(200) = ""
    do_not_contact: bool = False
    next_follow_up_date: date | None = None


class LeadCreate(LeadFields):
    # Set after the user has seen a "possible duplicate" warning and wants to continue.
    allow_possible_duplicate: bool = False


class LeadUpdate(LeadCreate):
    """Same fields, but only the ones sent are changed."""
    business_name: Required(200) = "unchanged"


class LeadOut(Output):
    id: int
    business_name: str
    industry: str
    contact_person: str
    phone: str
    whatsapp: str
    email: str
    city: str
    state: str
    address: str
    website_url: str
    social_url: str
    source: str
    website_status: str
    status: str
    notes: str
    consent_status: str
    consent_source: str
    consent_at: datetime | None
    do_not_contact: bool
    last_contacted_at: datetime | None
    next_follow_up_date: date | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime


class LeadPage(BaseModel):
    items: list[LeadOut]
    total: int
    page: int
    page_size: int


class LeadBrief(Output):
    id: int
    business_name: str
    contact_person: str
    phone: str
    whatsapp: str
    city: str
    status: str
    consent_status: str
    do_not_contact: bool


class EraseIn(Input):
    confirm_name: Required(200)


# ---- outreach ---------------------------------------------------------
class DraftIn(Input):
    lead_id: int
    channel: Channel = Channel.WHATSAPP_MANUAL
    body: Required(4000)


class DraftUpdate(Input):
    channel: Channel | None = None
    body: Required(4000) | None = None


class MarkSentIn(Input):
    sent_at: datetime | None = None


class ResponseIn(Input):
    response_status: ResponseStatus
    response_notes: Text_(2000) = ""


class OutreachOut(Output):
    id: int
    lead_id: int
    channel: str
    body: str
    status: str
    sent_at: datetime | None
    response_status: str | None
    replied_at: datetime | None
    response_notes: str
    delivery_status: str | None
    created_at: datetime
    updated_at: datetime
    lead: LeadBrief


class OutreachPage(BaseModel):
    items: list[OutreachOut]
    total: int
    page: int
    page_size: int


# ---- follow-ups -------------------------------------------------------
class FollowUpIn(Input):
    lead_id: int
    due_date: date
    notes: Text_(2000) = ""


class FollowUpUpdate(Input):
    due_date: date | None = None
    notes: Text_(2000) | None = None


class CompleteIn(Input):
    outcome: Text_(2000) = ""
    next_due_date: date | None = None
    next_notes: Text_(2000) = ""


class FollowUpOut(Output):
    id: int
    lead_id: int
    due_date: date
    notes: str
    outcome: str
    status: str
    completed_at: datetime | None
    lead: LeadBrief
    previous_interaction: str | None = None
    previous_interaction_at: datetime | None = None


class FollowUpList(BaseModel):
    items: list[FollowUpOut]
    counts: dict[str, int]
    total: int
    page: int
    page_size: int
    today: date


# ---- conversations ----------------------------------------------------
class ConversationOut(Output):
    id: int
    lead_id: int | None
    contact_name: str
    phone: str
    status: ConversationStatus
    unread_count: int
    last_message_preview: str
    last_message_at: datetime | None


class MessageOut(Output):
    id: int
    direction: str
    body: str
    sent_at: datetime
    delivery_status: str | None


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]


class ConversationList(BaseModel):
    items: list[ConversationOut]
    connected: bool


class ReplyIn(Input):
    body: Required(4000)


# ---- settings ---------------------------------------------------------
class BusinessFields(Input):
    business_name: Required(200)
    email: OptionalEmail = ""
    phone: OptionalPhone = ""
    website: OptionalUrl = ""
    address: Text_(500) = ""
    description: Text_(2000) = ""
    sender_name: Text_(120) = ""
    message_template: Text_(4000) = ""


class BusinessOut(Output):
    business_name: str
    email: str
    phone: str
    website: str
    address: str
    description: str
    sender_name: str
    message_template: str
