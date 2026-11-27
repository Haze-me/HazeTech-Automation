from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import select

from ..config import get_settings
from ..deps import DB, CurrentUser
from ..models import User
from ..schemas import LoginIn, PasswordIn, PreferencesIn, ProfileIn, UserOut
from ..security import (
    COOKIE_NAME, create_token, hash_password, login_by_account, login_by_ip, verify_password,
)
from ..services import activity

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_cookie(response: Response, user: User) -> None:
    settings = get_settings()
    response.set_cookie(
        COOKIE_NAME, create_token(user.id, user.token_version),
        max_age=settings.access_token_minutes * 60, path="/",
        httponly=True, secure=settings.cookie_secure, samesite="lax",
    )


def _confirm_password(user: User, password: str) -> None:
    """Used for sensitive changes. Limited like login, so a stolen session cannot guess freely."""
    key = f"confirm:{user.id}"
    wait = login_by_account.retry_after(key)
    if wait:
        raise HTTPException(429, "Too many wrong passwords. Try again later",
                            headers={"Retry-After": str(wait)})
    if not verify_password(password, user.password_hash):
        login_by_account.fail(key)
        raise HTTPException(422, "Current password is incorrect")
    login_by_account.clear(key)


@router.post("/login", response_model=UserOut)
def login(data: LoginIn, request: Request, response: Response, db: DB):
    email = data.email.lower()
    ip = request.client.host if request.client else "unknown"
    account = f"{ip}:{email}"
    wait = max(login_by_account.retry_after(account), login_by_ip.retry_after(ip))
    if wait:
        raise HTTPException(429, f"Too many attempts. Try again in {(wait + 59) // 60} minute(s)",
                            headers={"Retry-After": str(wait)})
    user = db.scalar(select(User).where(User.email == email))
    if not verify_password(data.password, user.password_hash if user else None) or not user.is_active:
        login_by_account.fail(account)
        login_by_ip.fail(ip)
        raise HTTPException(401, "Incorrect email or password")
    login_by_account.clear(account)
    _set_cookie(response, user)
    return user


@router.post("/logout", status_code=204)
def logout(response: Response, db: DB, user: CurrentUser):
    user.token_version += 1  # also makes any copied cookie useless
    db.commit()
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True,
                           secure=get_settings().cookie_secure, samesite="lax")


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user


@router.put("/profile", response_model=UserOut)
def update_profile(data: ProfileIn, db: DB, user: CurrentUser):
    if data.email != user.email:
        _confirm_password(user, data.current_password)
        if db.scalar(select(User.id).where(User.email == data.email)):
            raise HTTPException(409, "That email is already used")
    user.full_name, user.email = data.full_name, data.email
    activity.log(db, user.id, "profile_updated", "Updated profile")
    db.commit()
    return user


@router.post("/password", status_code=204)
def change_password(data: PasswordIn, response: Response, db: DB, user: CurrentUser):
    _confirm_password(user, data.current_password)
    if data.new_password == data.current_password:
        raise HTTPException(422, "Choose a password different from the current one")
    user.password_hash = hash_password(data.new_password)
    user.token_version += 1  # signs out other devices
    activity.log(db, user.id, "password_changed", "Changed password")
    db.commit()
    _set_cookie(response, user)  # keep this device signed in


@router.put("/preferences", response_model=UserOut)
def update_preferences(data: PreferencesIn, db: DB, user: CurrentUser):
    user.preferences = data.model_dump()
    db.commit()
    return user
