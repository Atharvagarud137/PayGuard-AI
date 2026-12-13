from datetime import datetime, timezone, timedelta
from uuid import uuid4

from app.database_models import WebhookDeliveryDB, WebhookEventDB
from app.services.webhook_worker import dispatch_pending_deliveries
from app.services.webhook_signing import canonical_event_bytes, sign_webhook, verify_webhook_signature
from tests.api.test_webhook_worker import _pending_delivery, _SyntheticReceiver, synthetic_receiver


def test_hmac_signature_is_canonical_and_tamper_evident():
    payload = {"b": 2, "a": "synthetic"}
    body = canonical_event_bytes(payload)
    assert body == canonical_event_bytes({"a": "synthetic", "b": 2})
    signature = sign_webhook(body, "synthetic-secret-material-123")
    assert verify_webhook_signature(body, signature, "synthetic-secret-material-123")
    assert not verify_webhook_signature(body + b" ", signature, "synthetic-secret-material-123")
    assert not verify_webhook_signature(body, "sha256=" + "0" * 64, "synthetic-secret-material-123")


def test_worker_sends_signature_over_canonical_event_body(db_session, synthetic_receiver):
    event, _ = _pending_delivery(db_session)
    dispatch_pending_deliveries(db_session, receiver_url=synthetic_receiver, destination_id="test-receiver")
    received = _SyntheticReceiver.received[0]
    body = canonical_event_bytes(received["payload"])
    assert received["signature"] == sign_webhook(body, "payguard-synthetic-ci-signing-key-v1")
    assert received["event_id"] == str(event.event_id)


def test_worker_delivers_events_in_occurred_at_order(db_session, synthetic_receiver):
    from tests.api.test_webhook_worker import _pending_delivery, _SyntheticReceiver
    later, later_delivery = _pending_delivery(db_session)
    earlier, earlier_delivery = _pending_delivery(db_session)
    earlier.occurred_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    later.occurred_at = datetime.now(timezone.utc)
    db_session.flush()
    first = dispatch_pending_deliveries(db_session, receiver_url=synthetic_receiver, destination_id="test-receiver", batch_size=1)
    assert first.delivered == 1
    assert _SyntheticReceiver.received[-1]["event_id"] == str(earlier.event_id)
    second = dispatch_pending_deliveries(db_session, receiver_url=synthetic_receiver, destination_id="test-receiver", batch_size=1)
    assert second.delivered == 1
    assert _SyntheticReceiver.received[-1]["event_id"] == str(later.event_id)


def test_unfinished_earlier_event_blocks_later_event_for_same_aggregate(db_session, synthetic_receiver):
    from tests.api.test_webhook_worker import _pending_delivery, _SyntheticReceiver
    earlier, earlier_delivery = _pending_delivery(db_session)
    later, later_delivery = _pending_delivery(db_session)
    later.aggregate_id = earlier.aggregate_id
    later.aggregate_type = earlier.aggregate_type
    later.occurred_at = earlier.occurred_at + timedelta(seconds=1)
    # The earlier event's failed delivery remains retryable, so later event is held.
    earlier_delivery.status = "dead_letter"
    earlier_delivery.attempt_count = 1
    earlier_delivery.last_attempt_at = datetime.now(timezone.utc)
    earlier_delivery.updated_at = earlier_delivery.last_attempt_at
    earlier_delivery.last_error = "synthetic terminal failure"
    db_session.flush()
    summary = dispatch_pending_deliveries(db_session, receiver_url=synthetic_receiver, destination_id="test-receiver", batch_size=5)
    assert summary.claimed == 0
    assert _SyntheticReceiver.received == []
