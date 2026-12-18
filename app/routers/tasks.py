from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import select

from app.models import Task, User
from app.routers.common import EntityId, find_or_404, save
from app.schemas import TaskCreate, TaskFilters, TaskRead, TaskUpdate
from app.security import CurrentUser, DbSession

router = APIRouter(prefix="/tasks", tags=["tasks"])


def visible_tasks_for(user: User):
    statement = select(Task)
    return statement if user.is_admin else statement.where(Task.user_id == user.id)


def find_visible_task(task_id: int, session: DbSession, user: User) -> Task:
    task = session.scalar(visible_tasks_for(user).where(Task.id == task_id))
    if task is None:
        raise HTTPException(404, "Task not found")
    return task


def check_owner(user: User, user_id: int) -> None:
    if user_id != user.id and not user.is_admin:
        raise HTTPException(403, "You can only access your own tasks")


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
def create_task(data: TaskCreate, session: DbSession, user: CurrentUser) -> Task:
    owner_id = data.user_id if data.user_id is not None else user.id
    check_owner(user, owner_id)
    if owner_id != user.id:
        find_or_404(session, User, owner_id)
    task = Task(**data.model_dump(exclude={"user_id"}), user_id=owner_id)
    session.add(task)
    save(session, "Task owner no longer exists")
    return task


@router.get("", response_model=list[TaskRead])
def list_tasks(filters: Annotated[TaskFilters, Query()], session: DbSession, user: CurrentUser) -> list[Task]:
    statement = visible_tasks_for(user)
    if filters.user_id is not None:
        check_owner(user, filters.user_id)
        statement = statement.where(Task.user_id == filters.user_id)
    if filters.status is not None:
        statement = statement.where(Task.status == filters.status)
    if filters.priority is not None:
        statement = statement.where(Task.priority == filters.priority)
    return list(session.scalars(statement.order_by(Task.id).offset(filters.offset).limit(filters.limit)))


@router.get("/{task_id}", response_model=TaskRead)
def read_task(task_id: EntityId, session: DbSession, user: CurrentUser) -> Task:
    return find_visible_task(task_id, session, user)


@router.patch("/{task_id}", response_model=TaskRead)
def update_task(task_id: EntityId, data: TaskUpdate, session: DbSession, user: CurrentUser) -> Task:
    task = find_visible_task(task_id, session, user)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(task, field, value)
    save(session, "Task data conflicts with an existing record")
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: EntityId, session: DbSession, user: CurrentUser) -> Response:
    session.delete(find_visible_task(task_id, session, user))
    save(session, "Task is still referenced")
    return Response(status_code=status.HTTP_204_NO_CONTENT)