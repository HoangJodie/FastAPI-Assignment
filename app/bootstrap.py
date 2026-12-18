import argparse
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.db import session_factory
from app.models import Company
from app.schemas import CompanyCreate, UserCreate
from app.security import build_user


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a company and its initial administrator")
    parser.add_argument("--company", required=True)
    parser.add_argument("--mode", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--username", required=True)
    parser.add_argument("--first-name", required=True)
    parser.add_argument("--last-name", required=True)
    args = parser.parse_args()

    password = getpass("Admin password (12-128 characters): ")
    if password != getpass("Confirm admin password: "):
        parser.error("Passwords do not match")

    try:
        data = CompanyCreate(name=args.company, mode=args.mode)
        with session_factory()() as session, session.begin():
            company = Company(**data.model_dump())
            session.add(company)
            session.flush()
            user = build_user(
                UserCreate(
                    company_id=company.id,
                    email=args.email,
                    username=args.username,
                    first_name=args.first_name,
                    last_name=args.last_name,
                    password=password,
                    is_admin=True,
                )
            )
            session.add(user)
    except ValidationError as error:
        parser.error(error.json(include_input=False, include_context=False, include_url=False))
    except IntegrityError:
        parser.error("Username or email is already in use")

    print(f"Created administrator {user.username!r} for company {company.name!r}.")


if __name__ == "__main__":
    main()