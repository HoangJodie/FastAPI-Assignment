from typing import Annotated, TypeVar

from fastapi import Depends, HTTPException, Path
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Company, Task, User
from app.security import require_admin

AdminUser = Annotated[User, Depends(require_admin)]
EntityId = Annotated[int, Path(gt=0, le=2_147_483_647)]
Entity = TypeVar("Entity", Company, User, Task)


def find_or_404(session: Session, model: type[Entity], identifier: int) -> Entity:
    record = session.get(model, identifier)
    if record is None:
        raise HTTPException(404, f"{model.__name__} not found")
    return record


def save(session: Session, conflict_detail: str) -> None:
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409, conflict_detail) from None