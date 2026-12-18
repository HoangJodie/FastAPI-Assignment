from datetime import datetime, timedelta, timezone
from typing import Annotated, Optional

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_session
from app.models import User
from app.schemas import UserCreate

password_hash = PasswordHash.recommended()
dummy_hash = password_hash.hash("placeholder-password-never-used-for-authentication")
bearer = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_session)]
ApiSettings = Annotated[Settings, Depends(get_settings)]


def build_user(data: UserCreate) -> User:
    return User(
        **data.model_dump(exclude={"password"}),
        hashed_password=password_hash.hash(data.password.get_secret_value()),
    )


def auth_error() -> HTTPException:
    return HTTPException(401, "Invalid credentials", headers={"WWW-Authenticate": "Bearer"})


def issue_token(user_id: int, settings: Settings) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=30)},
        settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )


def get_current_user(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(bearer)],
    session: DbSession,
    settings: ApiSettings,
) -> User:
    if credentials is None:
        raise auth_error()
    try:
        claims = jwt.decode(
            credentials.credentials,
            settings.jwt_secret.get_secret_value(),
            algorithms=["HS256"],
            options={"require": ["sub", "iat", "exp"]},
        )
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise auth_error() from None

    user = session.get(User, user_id)
    if user is None or not user.is_active:
        raise auth_error()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if not user.is_admin:
        raise HTTPException(403, "Administrator access required")
    return user