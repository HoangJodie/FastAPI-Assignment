"""Create the company, user and task tables."""

from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "companies",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.Text),
        sa.Column("mode", sa.String(40), nullable=False),
        sa.Column("rating", sa.Integer, nullable=False, server_default="0"),
        sa.CheckConstraint("rating BETWEEN 0 AND 5", name="ck_companies_rating"),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("company_id", sa.Integer, sa.ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("email", sa.String(254), nullable=False, unique=True),
        sa.Column("username", sa.String(50), nullable=False, unique=True),
        sa.Column("first_name", sa.String(80), nullable=False),
        sa.Column("last_name", sa.String(80), nullable=False),
        sa.Column("hashed_password", sa.Text, nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("is_admin", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_users_company_id", "users", ["company_id"])
    op.create_table(
        "tasks",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("summary", sa.String(160), nullable=False),
        sa.Column("description", sa.Text),
        sa.Column(
            "status", sa.Enum("todo", "in_progress", "done", name="ck_tasks_status", native_enum=False, create_constraint=True),
            nullable=False, server_default="todo",
        ),
        sa.Column(
            "priority", sa.Enum("low", "medium", "high", name="ck_tasks_priority", native_enum=False, create_constraint=True),
            nullable=False, server_default="medium",
        ),
    )
    op.create_index("ix_tasks_user_id", "tasks", ["user_id"])


def downgrade() -> None:
    op.drop_table("tasks")
    op.drop_table("users")
    op.drop_table("companies")