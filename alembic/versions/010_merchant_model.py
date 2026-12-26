
"""Create merchant persistence table.

Revision ID: 010_merchant_model
Revises: 009_webhook_event_model
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "010_merchant_model"
down_revision: Union[str, Sequence[str], None] = "009_webhook_event_model"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "merchants",
        sa.Column(
            "merchant_id",
            sa.String(length=255),
            nullable=False,
        ),
        sa.Column(
            "name",
            sa.String(length=255),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'ACTIVE'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint(
            "merchant_id",
            name="pk_merchants",
        ),
        sa.CheckConstraint(
            "length(trim(merchant_id)) > 0",
            name="ck_merchants_id_not_blank",
        ),
        sa.CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_merchants_name_not_blank",
        ),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'INACTIVE', 'SUSPENDED')",
            name="ck_merchants_valid_status",
        ),
    )

    op.create_index(
        "ix_merchants_status",
        "merchants",
        ["status"],
        unique=False,
    )

    # Apply application-role permissions when the role exists.
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM pg_roles
                WHERE rolname = 'payguard_app'
            ) THEN
                REVOKE ALL PRIVILEGES
                    ON TABLE public.merchants
                    FROM payguard_app, PUBLIC;

                GRANT SELECT, INSERT
                    ON TABLE public.merchants
                    TO payguard_app;

                GRANT UPDATE (name, status, updated_at)
                    ON TABLE public.merchants
                    TO payguard_app;
            END IF;
        END
        $$
    """)


def downgrade() -> None:
    op.drop_index(
        "ix_merchants_status",
        table_name="merchants",
    )

    op.drop_table("merchants")
