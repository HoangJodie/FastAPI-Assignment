from fastapi import APIRouter
from sqlalchemy import select

from app.models import User
from app.schemas import Login, Token
from app.security import ApiSettings, DbSession, auth_error, dummy_hash, issue_token, password_hash

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
def login(data: Login, session: DbSession, settings: ApiSettings) -> Token:
    user = session.scalar(select(User).where(User.username == data.username))
    hashed = user.hashed_password if user is not None else dummy_hash
    valid = password_hash.verify(data.password.get_secret_value(), hashed)
    if not valid or user is None or not user.is_active:
        raise auth_error()
    return Token(access_token=issue_token(user.id, settings))