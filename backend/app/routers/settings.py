from fastapi import APIRouter, Depends
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..config import get_settings
from ..deps import DB, CurrentUser, current_user
from ..models import BusinessSettings
from ..schemas import BusinessFields, BusinessOut
from ..services import activity

router = APIRouter(prefix="/settings", tags=["Settings"], dependencies=[Depends(current_user)])


def get_business(db: Session) -> BusinessSettings:
    row = db.get(BusinessSettings, 1)
    if row is None:
        db.execute(insert(BusinessSettings).values(id=1).on_conflict_do_nothing())
        db.commit()
        row = db.get(BusinessSettings, 1)
    return row


@router.get("/business", response_model=BusinessOut)
def read_business(db: DB):
    return get_business(db)


@router.put("/business", response_model=BusinessOut)
def update_business(data: BusinessFields, db: DB, user: CurrentUser):
    row = get_business(db)
    for field, value in data.model_dump().items():
        setattr(row, field, value)
    activity.log(db, user.id, "business_updated", "Updated business profile")
    db.commit()
    return row


@router.get("/integrations")
def integrations():
    """Reports only whether each value is set. Secret values never leave the server."""
    s = get_settings()
    whatsapp = {
        "WHATSAPP_ACCESS_TOKEN": bool(s.whatsapp_access_token),
        "WHATSAPP_PHONE_NUMBER_ID": bool(s.whatsapp_phone_number_id),
        "WHATSAPP_BUSINESS_ACCOUNT_ID": bool(s.whatsapp_business_account_id),
        "WHATSAPP_APP_SECRET": bool(s.whatsapp_app_secret),
        "WHATSAPP_WEBHOOK_VERIFY_TOKEN": bool(s.whatsapp_webhook_verify_token),
    }
    return {
        "whatsapp": {"active": False, "variables": whatsapp},
        "ai": {"active": False, "variables": {"AI_API_KEY": bool(s.ai_api_key)}},
    }
