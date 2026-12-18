# To-dos API

An assignment implementation using FastAPI, Uvicorn, SQLAlchemy, Alembic, and PostgreSQL.

## Run locally

From the project directory, using Python 3.11+ recommended:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env
openssl rand -hex 32
```

Set `JWT_SECRET` in `.env` to the generated value. Do not commit `.env`.
The example database password is for local development only. If you change it,
update both `POSTGRES_PASSWORD` and the password in `DATABASE_URL`.

Start PostgreSQL using Docker Compose:

```sh
docker compose up -d --wait db
```

Alternatively, use a local PostgreSQL server. On macOS with Homebrew, run
`brew services start postgresql@17` (install `postgresql@17` first if needed), then
`"$(brew --prefix postgresql@17)/bin/createdb" todo`. For a default Homebrew PostgreSQL
setup, set `DATABASE_URL=postgresql+psycopg:///todo` in `.env` to use the local socket
and your macOS username. Use only one PostgreSQL option at a time on port 5432.

Apply the migration and create the first company and admin account:

```sh
alembic upgrade head
python -m app.bootstrap --company "Example Ltd" --mode hybrid \
  --email admin@example.com --username admin --first-name Todo --last-name Admin
uvicorn app.main:app --reload
```

The bootstrap command prompts for a password (12-128 characters). Open
<http://127.0.0.1:8000/docs>, call `POST /auth/login` with JSON containing `username`
and `password`, then select **Authorize** and paste the returned `access_token`.
For other clients, send `Authorization: Bearer <access_token>`. Tokens expire
after 30 minutes, and inactive users cannot log in or use existing tokens.

## API

| Routes | Access |
| --- | --- |
| `GET /health`, `POST /auth/login` | Public |
| `GET /users/me` | Current active user |
| `GET`, `POST /companies`; `GET`, `PATCH`, `DELETE /companies/{id}` | Admin |
| `GET`, `POST /users`; `GET`, `PATCH`, `DELETE /users/{id}` | Admin |
| `GET`, `POST /tasks`; `GET`, `PATCH`, `DELETE /tasks/{id}` | Owner or admin |

A company can have many users, and a user can have many tasks. Admins have global
access and can set `user_id` when creating a task for another user. Regular users
can see and change only their own tasks. Task ownership cannot be changed by `PATCH`.
Deleting a company with users or a user with tasks returns `409`; dependent data
must first be moved (users) or removed (tasks).

All lists accept `offset` and `limit` (default 20, max 100). The task list also
accepts `status`, `priority`, and `user_id`. Task status is `todo`, `in_progress`,
or `done`; priority is `low`, `medium`, or `high`. Company `mode` is free-form text;
`rating` is an integer from 0 through 5. Usernames and emails are case-insensitive
on input and stored lowercase. Passwords are hashed with Argon2.

## Tests and layout

```sh
python -m pytest -q
TEST_DATABASE_URL='postgresql+psycopg:///todo_test' python -m pytest -q
alembic check
```

The first command runs against SQLite in memory. For PostgreSQL, create a dedicated
test database and set `TEST_DATABASE_URL`; the test user must be able to create
schemas. The tests apply Alembic migrations to a disposable schema for each test.
`alembic downgrade base` is available for a disposable database, but drops all
application tables and their data.

`app/models.py` defines the ORM models, `app/schemas.py` handles validation,
`app/routers/` contains routes and queries, and `app/security.py` provides
authentication and authorization dependencies. Migrations live in `migrations/`.