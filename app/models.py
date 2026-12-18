from enum import Enum
from typing import Optional

from sqlalchemy import CheckConstraint, Enum as SqlEnum, ForeignKey, String, Text, false, true
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class TaskStatus(str, Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"


class TaskPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Company(Base):
    __tablename__ = "companies"
    __table_args__ = (CheckConstraint("rating BETWEEN 0 AND 5", name="ck_companies_rating"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[Optional[str]] = mapped_column(Text)
    mode: Mapped[str] = mapped_column(String(40))
    rating: Mapped[int] = mapped_column(server_default="0")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="RESTRICT"), index=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    first_name: Mapped[str] = mapped_column(String(80))
    last_name: Mapped[str] = mapped_column(String(80))
    hashed_password: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(server_default=true())
    is_admin: Mapped[bool] = mapped_column(server_default=false())


def enum_values(enum_type: type[Enum]) -> list[str]:
    return [member.value for member in enum_type]


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    summary: Mapped[str] = mapped_column(String(160))
    description: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[TaskStatus] = mapped_column(
        SqlEnum(TaskStatus, name="ck_tasks_status", native_enum=False, create_constraint=True, values_callable=enum_values),
        server_default=TaskStatus.TODO.value,
    )
    priority: Mapped[TaskPriority] = mapped_column(
        SqlEnum(TaskPriority, name="ck_tasks_priority", native_enum=False, create_constraint=True, values_callable=enum_values),
        server_default=TaskPriority.MEDIUM.value,
    )