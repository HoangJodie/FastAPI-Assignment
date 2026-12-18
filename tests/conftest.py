import os
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateSchema, DropSchema

from app.config import Settings, get_settings
from app.db import get_session
from app.main import app
from app.models import Company
from app.schemas import UserCreate
from app.security import build_user, issue_token

TEST_PASSWORD = "password-for-tests-only"


@pytest.fixture
def engine():
    postgres_url = os.getenv("TEST_DATABASE_URL")
    if postgres_url:
        setup_engine = create_engine(postgres_url)
        schema = f"test_{uuid4().hex}"
        with setup_engine.begin() as connection:
            connection.execute(CreateSchema(schema))
        test_engine = create_engine(postgres_url, connect_args={"options": f"-csearch_path={schema}"})
        try:
            yield test_engine
        finally:
            test_engine.dispose()
            with setup_engine.begin() as connection:
                connection.execute(DropSchema(schema, cascade=True))
            setup_engine.dispose()
    else:
        test_engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

        @event.listens_for(test_engine, "connect")
        def enable_foreign_keys(connection, record):
            connection.execute("PRAGMA foreign_keys=ON")

        try:
            yield test_engine
        finally:
            test_engine.dispose()


@pytest.fixture
def factory(engine):
    with engine.begin() as connection:
        config = Config("alembic.ini", attributes={"connection": connection})
        command.upgrade(config, "head")
    return sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
def settings():
    return Settings(database_url="sqlite://", jwt_secret="test-key-not-used-outside-the-suite")


@pytest.fixture
def client(factory, settings):
    def session_override():
        with factory() as session:
            yield session

    app.dependency_overrides.update({get_session: session_override, get_settings: lambda: settings})
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def accounts(factory):
    with factory.begin() as session:
        company = Company(name="Example", mode="remote")
        session.add(company)
        session.flush()
        users = {
            name: build_user(UserCreate(
                company_id=company.id,
                email=f"{name}@example.com",
                username=name,
                first_name=name.title(),
                last_name="Tester",
                password=TEST_PASSWORD,
                is_admin=name == "admin",
            ))
            for name in ("admin", "owner", "other")
        }
        session.add_all(users.values())
    return users


@pytest.fixture
def headers(accounts, settings):
    return {
        name: {"Authorization": f"Bearer {issue_token(user.id, settings)}"}
        for name, user in accounts.items()
    }