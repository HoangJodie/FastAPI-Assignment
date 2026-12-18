from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import select

from app.models import Company, User
from app.routers.common import AdminUser, EntityId, find_or_404, save
from app.schemas import Pagination, UserCreate, UserRead, UserUpdate
from app.security import CurrentUser, DbSession, build_user, password_hash

router = APIRouter(prefix="/users", tags=["users"])
user_conflict = "Username or email is already in use, or the company no longer exists"


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreate, session: DbSession, admin: AdminUser) -> User:
    find_or_404(session, Company, data.company_id)
    user = build_user(data)
    session.add(user)
    save(session, user_conflict)
    return user


@router.get("", response_model=list[UserRead])
def list_users(page: Annotated[Pagination, Query()], session: DbSession, admin: AdminUser) -> list[User]:
    statement = select(User).order_by(User.id).offset(page.offset).limit(page.limit)
    return list(session.scalars(statement))


@router.get("/me", response_model=UserRead)
def read_me(user: CurrentUser) -> User:
    return user


@router.get("/{user_id}", response_model=UserRead)
def read_user(user_id: EntityId, session: DbSession, admin: AdminUser) -> User:
    return find_or_404(session, User, user_id)


@router.patch("/{user_id}", response_model=UserRead)
def update_user(user_id: EntityId, data: UserUpdate, session: DbSession, admin: AdminUser) -> User:
    user = find_or_404(session, User, user_id)
    if user.id == admin.id and (data.is_active is False or data.is_admin is False):
        raise HTTPException(409, "Administrators cannot deactivate or demote themselves")
    if data.company_id is not None:
        find_or_404(session, Company, data.company_id)
    for field, value in data.model_dump(exclude_unset=True, exclude={"password"}).items():
        setattr(user, field, value)
    if data.password is not None:
        user.hashed_password = password_hash.hash(data.password.get_secret_value())
    save(session, user_conflict)
    return user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: EntityId, session: DbSession, admin: AdminUser) -> Response:
    if user_id == admin.id:
        raise HTTPException(409, "Administrators cannot delete themselves")
    session.delete(find_or_404(session, User, user_id))
    save(session, "User still has tasks")
    return Response(status_code=status.HTTP_204_NO_CONTENT)