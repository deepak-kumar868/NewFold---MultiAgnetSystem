"""pagila assignment schema additions

Revision ID: 002
Revises: 001
Create Date: 2026-06-13 00:00:00.000000
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add the assignment-required Pagila extensions when base tables exist."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "film" in tables:
        film_columns = {column["name"] for column in inspector.get_columns("film")}
        if "streaming_available" not in film_columns:
            op.add_column(
                "film",
                sa.Column(
                    "streaming_available",
                    sa.Boolean(),
                    nullable=False,
                    server_default=sa.false(),
                ),
            )

    customer_table, customer_pk = _customer_reference(tables)
    if customer_table and "streaming_subscription" not in tables:
        op.create_table(
            "streaming_subscription",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("customer_id", sa.Integer(), nullable=False),
            sa.Column("plan_name", sa.String(length=50), nullable=False),
            sa.Column("status", sa.String(length=30), nullable=False),
            sa.Column("start_date", sa.Date(), nullable=False),
            sa.Column("end_date", sa.Date(), nullable=True),
            sa.Column(
                "auto_renew",
                sa.Boolean(),
                nullable=False,
                server_default=sa.true(),
            ),
            sa.ForeignKeyConstraint(["customer_id"], [f"{customer_table}.{customer_pk}"]),
            sa.PrimaryKeyConstraint("id"),
        )
        _seed_subscription(customer_table, customer_pk)


def downgrade() -> None:
    """Remove only the assignment-specific additions if present."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "streaming_subscription" in tables:
        op.drop_table("streaming_subscription")

    if "film" in tables:
        film_columns = {column["name"] for column in inspector.get_columns("film")}
        if "streaming_available" in film_columns:
            op.drop_column("film", "streaming_available")


def _customer_reference(tables: set[str]) -> tuple[str | None, str | None]:
    """Return the available customer table and primary key column."""
    if "customer" in tables:
        return "customer", "customer_id"
    if "customers" in tables:
        return "customers", "id"
    return None, None


def _seed_subscription(customer_table: str, customer_pk: str) -> None:
    """Seed one local subscription for assignment testing."""
    op.execute(
        sa.text(
            f"""
            INSERT INTO streaming_subscription
                (customer_id, plan_name, status, start_date, end_date, auto_renew)
            SELECT {customer_pk}, 'premium', 'active', CURRENT_DATE, NULL, TRUE
            FROM {customer_table}
            ORDER BY {customer_pk}
            LIMIT 1
            """
        )
    )
