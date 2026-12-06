"""Add webhook event and delivery persistence models.

Revision ID: 009_webhook_event_model
Revises: 008_scenario_replay_metadata
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "009_webhook_event_model"
down_revision: Union[str, Sequence[str], None] = "008_scenario_replay_metadata"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "webhook_events",
        sa.Column("event_id", sa.String(36), nullable=False),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("aggregate_type", sa.String(50), nullable=False),
        sa.Column("aggregate_id", sa.String(128), nullable=False),
        sa.Column("payload_json", postgresql.JSONB(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("correlation_id", sa.String(128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("event_id", name="pk_webhook_events"),
        sa.CheckConstraint("schema_version >= 1", name="ck_webhook_events_schema_version_positive"),
        sa.CheckConstraint(
            "event_type IN ('payment.authorized', 'payment.declined', 'payment.captured', 'payment.settled', 'payment.refunded')",
            name="ck_webhook_events_event_type",
        ),
        sa.CheckConstraint("jsonb_typeof(payload_json) = 'object'", name="ck_webhook_events_payload_object"),
    )
    op.create_index("ix_webhook_events_aggregate", "webhook_events", ["aggregate_type", "aggregate_id", "occurred_at"])
    op.create_index("ix_webhook_events_type_created", "webhook_events", ["event_type", "created_at"])

    op.create_table(
        "webhook_deliveries",
        sa.Column("delivery_id", sa.String(36), nullable=False),
        sa.Column("event_id", sa.String(36), nullable=False),
        sa.Column("destination_id", sa.String(128), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(1000), nullable=True),
        sa.PrimaryKeyConstraint("delivery_id", name="pk_webhook_deliveries"),
        sa.ForeignKeyConstraint(["event_id"], ["webhook_events.event_id"], name="fk_webhook_deliveries_event", ondelete="RESTRICT"),
        sa.UniqueConstraint("event_id", "destination_id", name="uq_webhook_deliveries_event_destination"),
        sa.CheckConstraint("status IN ('pending', 'in_progress', 'delivered', 'retryable', 'dead_letter')", name="ck_webhook_deliveries_status"),
        sa.CheckConstraint("attempt_count >= 0", name="ck_webhook_deliveries_attempt_count_non_negative"),
        sa.CheckConstraint(
            "(status = 'pending' AND attempt_count = 0 AND last_attempt_at IS NULL AND next_attempt_at IS NULL AND delivered_at IS NULL AND last_error IS NULL) OR "
            "(status = 'in_progress' AND attempt_count >= 1 AND last_attempt_at IS NOT NULL AND last_attempt_at >= created_at AND next_attempt_at IS NULL AND delivered_at IS NULL AND last_error IS NULL) OR "
            "(status = 'delivered' AND attempt_count >= 1 AND last_attempt_at IS NOT NULL AND delivered_at IS NOT NULL AND next_attempt_at IS NULL AND last_error IS NULL AND delivered_at >= last_attempt_at) OR "
            "(status = 'retryable' AND attempt_count >= 1 AND last_attempt_at IS NOT NULL AND next_attempt_at IS NOT NULL AND delivered_at IS NULL AND last_error IS NOT NULL AND length(last_error) > 0 AND next_attempt_at >= last_attempt_at) OR "
            "(status = 'dead_letter' AND attempt_count >= 1 AND last_attempt_at IS NOT NULL AND next_attempt_at IS NULL AND delivered_at IS NULL AND last_error IS NOT NULL AND length(last_error) > 0)",
            name="ck_webhook_deliveries_lifecycle",
        ),
        sa.CheckConstraint("updated_at >= created_at", name="ck_webhook_deliveries_updated_at_order"),
    )
    op.create_index("ix_webhook_deliveries_status_next_attempt", "webhook_deliveries", ["status", "next_attempt_at"])
    op.create_index("ix_webhook_deliveries_event", "webhook_deliveries", ["event_id"])

    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'payguard_app') THEN
                REVOKE ALL PRIVILEGES ON TABLE public.webhook_events, public.webhook_deliveries FROM payguard_app, PUBLIC;
                GRANT SELECT, INSERT ON TABLE public.webhook_events TO payguard_app;
                GRANT SELECT, INSERT ON TABLE public.webhook_deliveries TO payguard_app;
                GRANT UPDATE (status, attempt_count, updated_at, last_attempt_at, next_attempt_at, delivered_at, last_error)
                    ON TABLE public.webhook_deliveries TO payguard_app;
            END IF;
        END
        $$;
    """)


def downgrade() -> None:
    op.drop_index("ix_webhook_deliveries_event", table_name="webhook_deliveries")
    op.drop_index("ix_webhook_deliveries_status_next_attempt", table_name="webhook_deliveries")
    op.drop_table("webhook_deliveries")
    op.drop_index("ix_webhook_events_type_created", table_name="webhook_events")
    op.drop_index("ix_webhook_events_aggregate", table_name="webhook_events")
    op.drop_table("webhook_events")
