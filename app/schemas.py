from typing import Annotated, ClassVar, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, StringConstraints, field_validator, model_validator

from app.models import TaskPriority, TaskStatus

RecordId = Annotated[int, Field(gt=0, le=2_147_483_647)]
Username = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[a-zA-Z0-9_.-]{3,50}$")]
PersonName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
CompanyName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
CompanyMode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
Rating = Annotated[int, Field(ge=0, le=5)]
Description = Annotated[str, StringConstraints(max_length=5000)]
Summary = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Password = Annotated[SecretStr, Field(min_length=12, max_length=128)]


class InputSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OutputSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Pagination(InputSchema):
    offset: Annotated[int, Field(ge=0, le=2_147_483_647)] = 0
    limit: Annotated[int, Field(ge=1, le=100)] = 20


class TaskFilters(Pagination):
    user_id: Optional[RecordId] = None
    status: Optional[TaskStatus] = None
    priority: Optional[TaskPriority] = None


class PatchSchema(InputSchema):
    nullable_fields: ClassVar[frozenset[str]] = frozenset()

    @model_validator(mode="after")
    def reject_invalid_patch(self):
        if not self.model_fields_set:
            raise ValueError("At least one field is required")
        for field in sorted(self.model_fields_set - self.nullable_fields):
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class CompanyCreate(InputSchema):
    name: CompanyName
    description: Optional[Description] = None
    mode: CompanyMode
    rating: Rating = 0


class CompanyUpdate(PatchSchema):
    nullable_fields = frozenset({"description"})

    name: Optional[CompanyName] = None
    description: Optional[Description] = None
    mode: Optional[CompanyMode] = None
    rating: Optional[Rating] = None


class CompanyRead(OutputSchema):
    id: int
    name: str
    description: Optional[str]
    mode: str
    rating: int


class UserCreate(InputSchema):
    company_id: RecordId
    email: EmailStr
    username: Username
    first_name: PersonName
    last_name: PersonName
    password: Password
    is_active: bool = True
    is_admin: bool = False

    @field_validator("email")
    @classmethod
    def normalize_email(cls, email: str) -> str:
        return email.lower()


class UserUpdate(PatchSchema):
    company_id: Optional[RecordId] = None
    email: Optional[EmailStr] = None
    username: Optional[Username] = None
    first_name: Optional[PersonName] = None
    last_name: Optional[PersonName] = None
    password: Optional[Password] = None
    is_active: Optional[bool] = None
    is_admin: Optional[bool] = None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, email: Optional[str]) -> Optional[str]:
        return email.lower() if email is not None else None


class UserRead(OutputSchema):
    id: int
    company_id: int
    email: EmailStr
    username: str
    first_name: str
    last_name: str
    is_active: bool
    is_admin: bool


class TaskCreate(InputSchema):
    summary: Summary
    description: Optional[Description] = None
    status: TaskStatus = TaskStatus.TODO
    priority: TaskPriority = TaskPriority.MEDIUM
    user_id: Optional[RecordId] = None


class TaskUpdate(PatchSchema):
    nullable_fields = frozenset({"description"})

    summary: Optional[Summary] = None
    description: Optional[Description] = None
    status: Optional[TaskStatus] = None
    priority: Optional[TaskPriority] = None


class TaskRead(OutputSchema):
    id: int
    user_id: int
    summary: str
    description: Optional[str]
    status: TaskStatus
    priority: TaskPriority


class Login(InputSchema):
    username: Username
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]


class Token(OutputSchema):
    access_token: str
    token_type: str = "bearer"