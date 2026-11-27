"""Password hashing, session tokens, and the login attempt limit."""
import time
from collections import defaultdict
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from .config import get_settings

COOKIE_NAME = "hazetech_session"
ALGORITHM = "HS256"
MIN_PASSWORD_LENGTH = 10

_hasher = PasswordHasher()
# Checked when the email is unknown, so both failures take about the same time.
_DUMMY_HASH = _hasher.hash("no-such-user-placeholder")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        _hasher.verify(password_hash or _DUMMY_HASH, password)
    except (VerificationError, InvalidHashError):
        return False
    return password_hash is not None


def create_token(user_id: int, token_version: int) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "ver": token_version,
        "iat": now,
        "exp": now + timedelta(minutes=get_settings().access_token_minutes),
    }
    return jwt.encode(payload, get_settings().secret_key, algorithm=ALGORITHM)


def read_token(token: str) -> tuple[int, int] | None:
    try:
        data = jwt.decode(
            token, get_settings().secret_key, algorithms=[ALGORITHM],
            options={"require": ["sub", "ver", "exp"]},
        )
        return int(data["sub"]), int(data["ver"])
    except (jwt.PyJWTError, ValueError, TypeError):
        return None


class AttemptLimiter:
    """Counts failed logins in memory. Run one backend process, or move this to Redis."""

    def __init__(self, limit: int, window_seconds: int):
        self.limit, self.window = limit, window_seconds
        self._failures: dict[str, list[float]] = defaultdict(list)

    def retry_after(self, key: str) -> int:
        cutoff = time.monotonic() - self.window
        recent = [t for t in self._failures.get(key, []) if t > cutoff]
        if not recent:
            self._failures.pop(key, None)
            return 0
        self._failures[key] = recent
        if len(recent) < self.limit:
            return 0
        return int(recent[0] - cutoff) + 1

    def fail(self, key: str) -> None:
        self._failures[key].append(time.monotonic())

    def clear(self, key: str | None = None) -> None:
        if key is None:
            self._failures.clear()
        else:
            self._failures.pop(key, None)


login_by_account = AttemptLimiter(limit=5, window_seconds=15 * 60)
login_by_ip = AttemptLimiter(limit=20, window_seconds=15 * 60)
