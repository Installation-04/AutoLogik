import time
from collections import defaultdict
from typing import Optional

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend import config
from backend.database import get_db
from backend.models import User
from backend.security import decode_token

_bearer = HTTPBearer(auto_error=False)


def current_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    db: Session = Depends(get_db),
) -> Optional[User]:
    if not config.AUTH_ENABLED:
        return None
    user_id = decode_token(creds.credentials) if creds else None
    user = db.get(User, user_id) if user_id else None
    if not user:
        raise HTTPException(401, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    return user


class LoginLimiter:
    """5 failures per (ip, username) within 5 minutes locks that pair out for the rest of the window."""

    def __init__(self, limit: int = 5, window: int = 300):
        self.limit, self.window = limit, window
        self._fails: dict[tuple, list[float]] = defaultdict(list)

    def _recent(self, key: tuple) -> list[float]:
        cutoff = time.time() - self.window
        self._fails[key] = [t for t in self._fails[key] if t > cutoff]
        return self._fails[key]

    def check(self, request: Request, username: str) -> None:
        key = (request.client.host if request.client else "?", username.lower())
        if len(self._recent(key)) >= self.limit:
            raise HTTPException(429, "Too many failed attempts, try again in a few minutes")

    def fail(self, request: Request, username: str) -> None:
        self._fails[(request.client.host if request.client else "?", username.lower())].append(time.time())

    def reset(self) -> None:
        self._fails.clear()


login_limiter = LoginLimiter()
