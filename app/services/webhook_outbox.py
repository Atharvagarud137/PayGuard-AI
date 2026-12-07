"""Transactional persistence for synthetic payment webhook outbox entries.

The event envelope and its pending delivery row are flushed through the
caller's SQLAlchemy session. This module never commits: payment state,
lifecycle history, audit/idempotency records, webhook event and delivery
must share the route's single transaction boundary.
"""
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from app.database_models import WebhookDeliveryDB, WebhookEventDB
from app.domain.webhooks import WebhookEvent, WebhookEventType
from app.models import Transaction


OUTBOX_DESTINATION_ID = "local-receiver"


def enqueue_payment_webhook(
    db: Session,
    transaction: Transaction,
    event_type: WebhookEventType,
    *,
    correlation_id: str | None = None,
) -> tuple[WebhookEventDB, WebhookDeliveryDB]:
    """Add one immutable event and its pending delivery in the caller's transaction.

    Only non-sensitive synthetic transaction metadata is included. Card
    numbers, authentication data, credentials and raw request/response
    bodies are deliberately excluded.
    """
    occurred_at = datetime.now(timezone.utc)
    payload = {
        "transaction_id": transaction.transaction_id,
        "status": transaction.status.value,
        "merchant_id": transaction.merchant_id,
        "authorized_amount": str(transaction.authorized_amount),
        "captured_amount": str(transaction.captured_amount),
        "settled_amount": str(transaction.settled_amount),
        "refunded_amount": str(transaction.refunded_amount),
    }
    envelope = WebhookEvent(
        event_type=event_type,
        aggregate_type="payment_transaction",
        aggregate_id=transaction.transaction_id,
        payload=payload,
        occurred_at=occurred_at,
        correlation_id=correlation_id,
    )
    event = WebhookEventDB(
        event_id=str(envelope.event_id),
        event_type=envelope.event_type.value,
        schema_version=envelope.schema_version,
        aggregate_type=envelope.aggregate_type,
        aggregate_id=envelope.aggregate_id,
        payload_json=envelope.payload,
        occurred_at=envelope.occurred_at,
        correlation_id=envelope.correlation_id,
    )
    delivery = WebhookDeliveryDB(
        delivery_id=str(uuid4()),
        event_id=str(envelope.event_id),
        destination_id=OUTBOX_DESTINATION_ID,
        status="pending",
        attempt_count=0,
    )
    # Flush the referenced immutable event before the delivery row. SQLAlchemy
    # cannot infer ordering from the scalar FK alone without a relationship.
    db.add(event)
    db.flush()
    db.add(delivery)
    db.flush()
    return event, delivery
