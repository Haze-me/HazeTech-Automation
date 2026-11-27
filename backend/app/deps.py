from typing import Annotated

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session

from .database import get_db
from .models import User
from .security import COOKIE_NAME, read_token

DB = Annotated[Session, Depends(get_db)]


def current_user(db: DB, token: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None) -> User:
    claims = read_token(token) if token else None
    user = db.get(User, claims[0]) if claims else None
    if not user or not user.is_active or user.token_version != claims[1]:
        raise HTTPException(401, "Please sign in")
    return user


CurrentUser = Annotated[User, Depends(current_user)]
