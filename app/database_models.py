
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


# ============================================================================
# Card Persistence Model
# ============================================================================

class MerchantDB(Base):
    __tablename__ = "merchants"
    merchant_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE", server_default="ACTIVE", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
    __table_args__ = (
        CheckConstraint("length(trim(merchant_id)) > 0", name="ck_merchants_id_not_blank"),
        CheckConstraint("length(trim(name)) > 0", name="ck_merchants_name_not_blank"),
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE', 'SUSPENDED')", name="ck_merchants_valid_status"),
    )


class CardDB(Base):
    """PostgreSQL persistence model for mock payment cards."""

    __tablename__ = "cards"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
    )

    card_number: Mapped[str] = mapped_column(
        String(19),
        nullable=False,
        unique=True,
        index=True,
    )

    cardholder_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    network: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )

    balance: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )

    expiry_date: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    transactions: Mapped[list["TransactionDB"]] = relationship(
        "TransactionDB",
        back_populates="card",
    )

    __table_args__ = (
        CheckConstraint(
            "balance >= 0",
            name="ck_cards_balance_non_negative",
        ),
    )


# ============================================================================
# Transaction Persistence Model
# ============================================================================

class TransactionDB(Base):
    """PostgreSQL persistence model for payment transactions."""

    __tablename__ = "transactions"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
    )

    card_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("cards.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    merchant_id: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        index=True,
    )

    authorized_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
    )

    captured_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
    )

    settled_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
    )

    refunded_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
    )

    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )

    decline_reason: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    card: Mapped["CardDB"] = relationship(
        "CardDB",
        back_populates="transactions",
    )

    events: Mapped[list["TransactionEventDB"]] = relationship(
        "TransactionEventDB",
        back_populates="transaction",
        cascade="all, delete-orphan",
        order_by="TransactionEventDB.created_at",
    )

    __table_args__ = (
        Index(
            "ix_transactions_card_status",
            "card_id",
            "status",
        ),
        CheckConstraint(
            "authorized_amount >= 0",
            name="ck_transactions_authorized_amount_non_negative",
        ),
        CheckConstraint(
            "captured_amount >= 0",
            name="ck_transactions_captured_amount_non_negative",
        ),
        CheckConstraint(
            "settled_amount >= 0",
            name="ck_transactions_settled_amount_non_negative",
        ),
        CheckConstraint(
            "refunded_amount >= 0",
            name="ck_transactions_refunded_amount_non_negative",
        ),
        CheckConstraint(
            "captured_amount <= authorized_amount",
            name="ck_transactions_capture_within_authorization",
        ),
        CheckConstraint(
            "settled_amount <= captured_amount",
            name="ck_transactions_settlement_within_capture",
        ),
        CheckConstraint(
            "refunded_amount <= settled_amount",
            name="ck_transactions_refund_within_settlement",
        ),
        CheckConstraint(
            "version >= 1",
            name="ck_transactions_version_positive",
        ),
        CheckConstraint(
            "status IN ('AUTHORIZED', 'DECLINED', 'CAPTURED', 'SETTLED', "
            "'PARTIALLY_REFUNDED', 'REFUNDED')",
            name="ck_transactions_valid_status",
        ),
        CheckConstraint(
            "(status IN ('AUTHORIZED', 'DECLINED') "
            "AND captured_amount = 0 AND settled_amount = 0 AND refunded_amount = 0) "
            "OR (status = 'CAPTURED' AND captured_amount > 0 "
            "AND settled_amount = 0 AND refunded_amount = 0) "
            "OR (status = 'SETTLED' AND settled_amount > 0 AND refunded_amount = 0) "
            "OR (status = 'PARTIALLY_REFUNDED' AND settled_amount > 0 "
            "AND refunded_amount > 0 AND refunded_amount < settled_amount) "
            "OR (status = 'REFUNDED' AND settled_amount > 0 "
            "AND refunded_amount = settled_amount)",
            name="ck_transactions_lifecycle_amount_consistency",
        ),
    )


# ============================================================================
# Transaction Event Persistence Model
# ============================================================================

class TransactionEventDB(Base):
    """Append-oriented persistence model for transaction lifecycle events."""

    __tablename__ = "transaction_events"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
    )

    transaction_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("transactions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    event_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )

    amount: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(12, 2),
        nullable=True,
    )

    status: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )

    metadata_json: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    transaction: Mapped["TransactionDB"] = relationship(
        "TransactionDB",
        back_populates="events",
    )

    __table_args__ = (
        CheckConstraint(
            "amount IS NULL OR amount >= 0",
            name="ck_transaction_events_amount_non_negative",
        ),
        Index(
            "ix_transaction_events_transaction_created",
            "transaction_id",
            "created_at",
        ),
    )


# ============================================================================
# Audit Event Persistence Model
# ============================================================================

class AuditEventDB(Base):
    """Persistence model for operational and payment audit events."""

    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
    )

    # Preserve the original transaction identifier as immutable audit context.
    # Historical audit rows must outlive synthetic transaction cleanup.
    transaction_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        nullable=True,
        index=True,
    )

    event_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )

    message: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    correlation_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
    )

    metadata_json: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
    )

    chain_sequence: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    previous_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    event_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )

    __table_args__ = (
        UniqueConstraint(
            "chain_sequence",
            name="uq_audit_events_chain_sequence",
        ),
        Index(
            "ix_audit_events_transaction_created",
            "transaction_id",
            "created_at",
        ),
        Index(
            "ix_audit_events_correlation_created",
            "correlation_id",
            "created_at",
        ),
    )


# ============================================================================
# Idempotency Persistence Model
# ============================================================================

class IdempotencyRecordDB(Base):
    """
    Persistence model for completed idempotent requests.

    The unique key constraint protects against duplicate key records.
    Atomic claiming and coordination of concurrent business operations
    must also be implemented in the repository/service layer.
    """

    __tablename__ = "idempotency_records"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
    )

    idempotency_key: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    fingerprint: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    response_json: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    __table_args__ = (
        UniqueConstraint(
            "idempotency_key",
            name="uq_idempotency_records_key",
        ),
    )


# ============================================================================
# Scenario Persistence Models
# ============================================================================

class ScenarioDefinitionDB(Base):
    """Insert-only persistence for validated, versioned scenario definitions."""

    __tablename__ = "scenario_definitions"

    scenario_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tags: Mapped[list] = mapped_column(JSONB, nullable=False)
    definition_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    definition_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("version >= 1", name="ck_scenario_definitions_version_positive"),
        CheckConstraint("schema_version >= 1", name="ck_scenario_definitions_schema_version_positive"),
        CheckConstraint("definition_sha256 ~ '^[0-9a-f]{64}$'",
                       name="ck_scenario_definitions_digest_format"),
    )


class ScenarioRunDB(Base):
    """Run lifecycle record with a frozen, hashed scenario definition snapshot."""

    __tablename__ = "scenario_runs"

    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    scenario_id: Mapped[str] = mapped_column(String(64), nullable=False)
    scenario_version: Mapped[int] = mapped_column(Integer, nullable=False)
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    failure_reason: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    replay_of_run_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    snapshot_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    snapshot_sha256: Mapped[str] = mapped_column(String(64), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(
            ["scenario_id", "scenario_version"],
            ["scenario_definitions.scenario_id", "scenario_definitions.version"],
            name="fk_scenario_runs_definition_version", ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(["replay_of_run_id"], ["scenario_runs.run_id"],
            name="fk_scenario_runs_replay_of_run", ondelete="RESTRICT"),
        CheckConstraint("replay_of_run_id IS NULL OR replay_of_run_id <> run_id",
            name="ck_scenario_runs_not_self_replay"),
        CheckConstraint("scenario_version >= 1", name="ck_scenario_runs_scenario_version_positive"),
        CheckConstraint("schema_version >= 1", name="ck_scenario_runs_schema_version_positive"),
        CheckConstraint("status IN ('pending', 'running', 'passed', 'failed', 'cancelled')",
                       name="ck_scenario_runs_status"),
        CheckConstraint(
            "(status = 'pending' AND started_at IS NULL AND finished_at IS NULL) OR "
            "(status = 'running' AND started_at IS NOT NULL AND finished_at IS NULL) OR "
            "(status IN ('passed', 'failed', 'cancelled') AND started_at IS NOT NULL "
            "AND finished_at IS NOT NULL AND finished_at >= started_at)",
            name="ck_scenario_runs_lifecycle",
        ),
        CheckConstraint("status <> 'passed' OR failure_reason IS NULL",
                       name="ck_scenario_runs_passed_without_failure_reason"),
        CheckConstraint("snapshot_sha256 ~ '^[0-9a-f]{64}$'",
                       name="ck_scenario_runs_snapshot_digest_format"),
        Index("ix_scenario_runs_scenario_version_created",
              "scenario_id", "scenario_version", "created_at"),
        Index("ix_scenario_runs_status_created", "status", "created_at"),
        Index("ix_scenario_runs_replay_of_run_id", "replay_of_run_id"),
    )


class ScenarioStepEvidenceDB(Base):
    """Insert-only step result evidence ordered within a scenario run."""

    __tablename__ = "scenario_step_evidence"

    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("scenario_runs.run_id", ondelete="RESTRICT"), primary_key=True)
    step_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    output_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    error: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    __table_args__ = (
        UniqueConstraint("run_id", "ordinal", name="uq_scenario_step_evidence_ordinal"),
        CheckConstraint("ordinal >= 1", name="ck_scenario_step_evidence_ordinal_positive"),
        CheckConstraint("status IN ('pending', 'running', 'passed', 'failed', 'skipped')", name="ck_scenario_step_evidence_status"),
    )


class ScenarioAssertionEvidenceDB(Base):
    """Insert-only assertion results ordered within a scenario run."""

    __tablename__ = "scenario_assertion_evidence"

    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("scenario_runs.run_id", ondelete="RESTRICT"), primary_key=True)
    assertion_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    expected_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    observed_json: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    message: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    __table_args__ = (
        UniqueConstraint("run_id", "ordinal", name="uq_scenario_assertion_evidence_ordinal"),
        CheckConstraint("ordinal >= 1", name="ck_scenario_assertion_evidence_ordinal_positive"),
        CheckConstraint("status IN ('pending', 'passed', 'failed', 'skipped')", name="ck_scenario_assertion_evidence_status"),
    )


class ScenarioRunEventDB(Base):
    """Append-only timeline events with a deterministic per-run sequence."""

    __tablename__ = "scenario_run_events"

    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("scenario_runs.run_id", ondelete="RESTRICT"), primary_key=True)
    sequence: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    step_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    assertion_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    payload_json: Mapped[dict] = mapped_column(JSONB, nullable=False)

    __table_args__ = (
        CheckConstraint("sequence >= 1", name="ck_scenario_run_events_sequence_positive"),
        CheckConstraint("event_type IN ('run_started', 'step_started', 'step_completed', 'step_failed', 'step_skipped', 'assertion_evaluated', 'run_completed')", name="ck_scenario_run_events_type"),
        Index("ix_scenario_run_events_run_sequence", "run_id", "sequence"),
    )


# ============================================================================ 
# Webhook Event and Delivery Persistence Models
# ============================================================================

class WebhookEventDB(Base):
    """Immutable event envelope emitted by the synthetic payment domain."""

    __tablename__ = "webhook_events"

    event_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False)
    aggregate_type: Mapped[str] = mapped_column(String(50), nullable=False)
    aggregate_id: Mapped[str] = mapped_column(String(128), nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    correlation_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("schema_version >= 1", name="ck_webhook_events_schema_version_positive"),
        CheckConstraint(
            "event_type IN ('payment.authorized', 'payment.declined', 'payment.captured', 'payment.settled', 'payment.refunded')",
            name="ck_webhook_events_event_type",
        ),
        CheckConstraint("jsonb_typeof(payload_json) = 'object'", name="ck_webhook_events_payload_object"),
        Index("ix_webhook_events_aggregate", "aggregate_type", "aggregate_id", "occurred_at"),
        Index("ix_webhook_events_type_created", "event_type", "created_at"),
    )


class WebhookDeliveryDB(Base):
    """Mutable delivery state associated with one immutable webhook event."""

    __tablename__ = "webhook_deliveries"

    delivery_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    event_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("webhook_events.event_id", ondelete="RESTRICT"), nullable=False
    )
    destination_id: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    last_attempt_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    next_attempt_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    __table_args__ = (
        UniqueConstraint("event_id", "destination_id", name="uq_webhook_deliveries_event_destination"),
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'delivered', 'retryable', 'dead_letter')",
            name="ck_webhook_deliveries_status",
        ),
        CheckConstraint("attempt_count >= 0", name="ck_webhook_deliveries_attempt_count_non_negative"),
        CheckConstraint(
            "(status = 'pending' AND attempt_count = 0 AND last_attempt_at IS NULL AND next_attempt_at IS NULL AND delivered_at IS NULL AND last_error IS NULL) OR "
            "(status = 'in_progress' AND attempt_count >= 1 AND last_attempt_at IS NOT NULL AND last_attempt_at >= created_at AND next_attempt_at IS NULL AND delivered_at IS NULL AND last_error IS NULL) OR "
            "(status = 'delivered' AND attempt_count >= 1 AND last_attempt_at IS NOT NULL AND delivered_at IS NOT NULL AND next_attempt_at IS NULL AND last_error IS NULL AND delivered_at >= last_attempt_at) OR "
            "(status = 'retryable' AND attempt_count >= 1 AND last_attempt_at IS NOT NULL AND next_attempt_at IS NOT NULL AND delivered_at IS NULL AND last_error IS NOT NULL AND length(last_error) > 0 AND next_attempt_at >= last_attempt_at) OR "
            "(status = 'dead_letter' AND attempt_count >= 1 AND last_attempt_at IS NOT NULL AND next_attempt_at IS NULL AND delivered_at IS NULL AND last_error IS NOT NULL AND length(last_error) > 0)",
            name="ck_webhook_deliveries_lifecycle",
        ),
        CheckConstraint("updated_at >= created_at", name="ck_webhook_deliveries_updated_at_order"),
        Index("ix_webhook_deliveries_status_next_attempt", "status", "next_attempt_at"),
        Index("ix_webhook_deliveries_event", "event_id"),
    )


# ============================================================================
# Payment Scheme Catalogue
# ============================================================================

class PaymentSchemeDB(Base):
    """Read-only catalogue entry for a supported synthetic card scheme."""

    __tablename__ = "payment_schemes"

    scheme_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    scheme_name: Mapped[str] = mapped_column(String(120), nullable=False)
    network_code: Mapped[str] = mapped_column(String(40), nullable=False)
    card_type: Mapped[str] = mapped_column(String(16), nullable=False)
    market_scope: Mapped[str] = mapped_column(String(20), nullable=False)
    primary_region: Mapped[str] = mapped_column(String(16), nullable=False)
    funding_model: Mapped[str] = mapped_column(String(24), nullable=False)
    supports_domestic: Mapped[bool] = mapped_column(nullable=False, default=True)
    supports_international: Mapped[bool] = mapped_column(nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ACTIVE")
    configuration: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("network_code IN ('VISA', 'MASTERCARD', 'RUPAY')", name="ck_payment_schemes_network_code"),
        CheckConstraint("length(trim(scheme_id)) > 0 AND length(trim(scheme_name)) > 0 AND length(trim(primary_region)) > 0", name="ck_payment_schemes_nonblank_text"),
        CheckConstraint("market_scope IN ('GLOBAL', 'REGIONAL', 'DOMESTIC')", name="ck_payment_schemes_market_scope"),
        CheckConstraint("(market_scope = 'GLOBAL' AND primary_region = 'GLOBAL') OR (market_scope IN ('REGIONAL', 'DOMESTIC') AND primary_region <> 'GLOBAL')", name="ck_payment_schemes_market_region_consistency"),
        CheckConstraint("market_scope <> 'DOMESTIC' OR supports_international = FALSE", name="ck_payment_schemes_domestic_international_support"),
        CheckConstraint("COALESCE((jsonb_typeof(configuration) = 'object' AND configuration ? 'transaction_types' AND configuration ? 'notes' AND configuration - 'transaction_types' - 'notes' = '{}'::jsonb AND jsonb_typeof(configuration->'transaction_types') = 'array' AND jsonb_array_length(configuration->'transaction_types') BETWEEN 1 AND 8 AND jsonb_typeof(configuration->'notes') = 'string' AND length(trim(configuration->>'notes')) BETWEEN 1 AND 500), FALSE)", name="ck_payment_schemes_configuration_shape"),
        CheckConstraint("funding_model IN ('BANK_ACCOUNT', 'CREDIT_LINE')", name="ck_payment_schemes_funding_model"),
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="ck_payment_schemes_status"),
        CheckConstraint("(card_type = 'DEBIT' AND funding_model = 'BANK_ACCOUNT') OR (card_type = 'CREDIT' AND funding_model = 'CREDIT_LINE')", name="ck_payment_schemes_funding_matches_type"),
        UniqueConstraint("network_code", "card_type", "primary_region", name="uq_payment_schemes_network_type_region"),
        Index("ix_payment_schemes_network_status", "network_code", "status"),
        Index("ix_payment_schemes_card_type_status", "card_type", "status"),
        Index("ix_payment_schemes_status_network_type", "status", "network_code", "card_type"),
    )
