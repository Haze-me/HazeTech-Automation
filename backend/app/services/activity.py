from sqlalchemy.orm import Session

from ..models import ActivityLog


def log(db: Session, user_id: int | None, action: str, description: str, lead_id: int | None = None) -> None:
    db.add(ActivityLog(user_id=user_id, lead_id=lead_id, action=action, description=description[:500]))
