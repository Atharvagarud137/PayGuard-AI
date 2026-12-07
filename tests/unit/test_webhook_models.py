from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.domain.webhooks import (
    WebhookDeliveryRecord,
    WebhookDeliveryStatus,
    WebhookEvent,
    WebhookEventType,
)


NOW = datetime(2026, 12, 6, 8, 0, tzinfo=timezone.utc)


def event():
    return WebhookEvent(
        event_type=WebhookEventType.PAYMENT_AUTHORIZED,
        aggregate_type="payment_transaction",
        aggregate_id=str(uuid4()),
        payload={"transaction_id": str(uuid4()), "amount": "25.00", "currency": "INR"},
        occurred_at=NOW,
    )


def test_webhook_event_has_versioned_typed_envelope():
    value = event()
    assert value.schema_version == 1
    assert value.event_id
    assert value.event_type == WebhookEventType.PAYMENT_AUTHORIZED
    assert value.model_config["extra"] == "forbid"


@pytest.mark.parametrize("payload", [
    {"card_number": "4111111111111111"},
    {"nested": {"cvv": "123"}},
    {"api_key": "not-a-real-key"},
    {"raw_request": {"body": "synthetic"}},
])
def test_webhook_event_rejects_sensitive_payload_keys(payload):
    with pytest.raises(ValidationError, match="prohibited sensitive field"):
        WebhookEvent(
            event_type=WebhookEventType.PAYMENT_AUTHORIZED,
            aggregate_type="payment_transaction",
            aggregate_id="synthetic-transaction",
            payload=payload,
        )


def test_webhook_event_rejects_naive_timestamp_and_oversized_payload():
    with pytest.raises(ValidationError, match="timezone-aware"):
        WebhookEvent(
            event_type=WebhookEventType.PAYMENT_AUTHORIZED,
            aggregate_type="payment_transaction",
            aggregate_id="synthetic-transaction",
            payload={},
            occurred_at=datetime(2026, 12, 6),
        )
    with pytest.raises(ValidationError, match="32768 bytes"):
        WebhookEvent(
            event_type=WebhookEventType.PAYMENT_AUTHORIZED,
            aggregate_type="payment_transaction",
            aggregate_id="synthetic-transaction",
            payload={"message": "x" * 33000},
        )


def test_webhook_event_rejects_non_json_and_non_finite_payload_values():
    with pytest.raises(ValidationError, match="JSON-compatible"):
        WebhookEvent(
            event_type=WebhookEventType.PAYMENT_AUTHORIZED,
            aggregate_type="payment_transaction",
            aggregate_id="synthetic-transaction",
            payload={"not_json": object()},
        )
    with pytest.raises(ValidationError, match="finite numbers"):
        WebhookEvent(
            event_type=WebhookEventType.PAYMENT_AUTHORIZED,
            aggregate_type="payment_transaction",
            aggregate_id="synthetic-transaction",
            payload={"amount": float("inf")},
        )


def test_delivery_state_transitions_and_attempt_count():
    pending = WebhookDeliveryRecord(event_id=event().event_id, destination_id="local-receiver", created_at=NOW, updated_at=NOW)
    sending = pending.transition_to(WebhookDeliveryStatus.IN_PROGRESS, at=NOW)
    assert sending.status == WebhookDeliveryStatus.IN_PROGRESS
    assert sending.attempt_count == 1
    retry = sending.transition_to(
        WebhookDeliveryStatus.RETRYABLE,
        at=NOW + timedelta(seconds=1),
        error="receiver unavailable",
        next_attempt_at=NOW + timedelta(seconds=5),
    )
    assert retry.attempt_count == 1
    assert retry.status == WebhookDeliveryStatus.RETRYABLE
    retrying = retry.transition_to(WebhookDeliveryStatus.IN_PROGRESS, at=NOW + timedelta(seconds=5))
    assert retrying.attempt_count == 2
    delivered = retrying.transition_to(WebhookDeliveryStatus.DELIVERED, at=NOW + timedelta(seconds=6))
    assert delivered.delivered_at == NOW + timedelta(seconds=6)
    assert delivered.status == WebhookDeliveryStatus.DELIVERED
    with pytest.raises(ValueError, match="invalid webhook delivery transition"):
        delivered.transition_to(WebhookDeliveryStatus.IN_PROGRESS, at=NOW + timedelta(seconds=7))


def test_delivery_can_be_terminally_dead_lettered():
    pending = WebhookDeliveryRecord(event_id=event().event_id, destination_id="local-receiver", created_at=NOW, updated_at=NOW)
    sending = pending.transition_to(WebhookDeliveryStatus.IN_PROGRESS, at=NOW)
    dead = sending.transition_to(
        WebhookDeliveryStatus.DEAD_LETTER,
        at=NOW + timedelta(seconds=1),
        error="attempt limit reached",
    )
    assert dead.status == WebhookDeliveryStatus.DEAD_LETTER
    with pytest.raises(ValueError, match="invalid webhook delivery transition"):
        dead.transition_to(WebhookDeliveryStatus.RETRYABLE, at=NOW + timedelta(seconds=2), error="again", next_attempt_at=NOW + timedelta(seconds=3))


def test_delivery_schema_rejects_inconsistent_state_and_naive_timestamps():
    event_id = event().event_id
    with pytest.raises(ValidationError, match="inconsistent"):
        WebhookDeliveryRecord(
            event_id=event_id,
            destination_id="local-receiver",
            status=WebhookDeliveryStatus.DELIVERED,
        )
    with pytest.raises(ValidationError, match="timezone-aware"):
        WebhookDeliveryRecord(
            event_id=event_id,
            destination_id="local-receiver",
            created_at=datetime(2026, 12, 6),
        )


def test_webhook_payload_allows_ordinary_company_field_name():
    value = WebhookEvent(
        event_type=WebhookEventType.PAYMENT_AUTHORIZED,
        aggregate_type="payment_transaction",
        aggregate_id="synthetic-transaction",
        payload={"company": "Synthetic Merchant Ltd"},
    )
    assert value.payload["company"] == "Synthetic Merchant Ltd"
