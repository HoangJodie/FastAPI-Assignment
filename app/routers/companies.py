from typing import Annotated

from fastapi import APIRouter, Query, Response, status
from sqlalchemy import select

from app.models import Company
from app.routers.common import AdminUser, EntityId, find_or_404, save
from app.schemas import CompanyCreate, CompanyRead, CompanyUpdate, Pagination
from app.security import DbSession

router = APIRouter(prefix="/companies", tags=["companies"])


@router.post("", response_model=CompanyRead, status_code=status.HTTP_201_CREATED)
def create_company(data: CompanyCreate, session: DbSession, admin: AdminUser) -> Company:
    company = Company(**data.model_dump())
    session.add(company)
    save(session, "Company data conflicts with an existing record")
    return company


@router.get("", response_model=list[CompanyRead])
def list_companies(page: Annotated[Pagination, Query()], session: DbSession, admin: AdminUser) -> list[Company]:
    statement = select(Company).order_by(Company.id).offset(page.offset).limit(page.limit)
    return list(session.scalars(statement))


@router.get("/{company_id}", response_model=CompanyRead)
def get_company(company_id: EntityId, session: DbSession, admin: AdminUser) -> Company:
    return find_or_404(session, Company, company_id)


@router.patch("/{company_id}", response_model=CompanyRead)
def update_company(company_id: EntityId, data: CompanyUpdate, session: DbSession, admin: AdminUser) -> Company:
    company = find_or_404(session, Company, company_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(company, field, value)
    save(session, "Company data conflicts with an existing record")
    return company


@router.delete("/{company_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_company(company_id: EntityId, session: DbSession, admin: AdminUser) -> Response:
    session.delete(find_or_404(session, Company, company_id))
    save(session, "Company still has users")
    return Response(status_code=status.HTTP_204_NO_CONTENT)