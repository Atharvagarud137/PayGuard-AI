from datetime import datetime, timezone, timedelta
from uuid import uuid4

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
    now = datetime.now(timezone.utc)
    later, _ = _pending_delivery(
        db_session, occurred_at=now, aggregate_id="ordering-aggregate"
    )
    earlier, _ = _pending_delivery(
        db_session,
        occurred_at=now - timedelta(minutes=5),
        aggregate_id="ordering-aggregate",
    )
    first = dispatch_pending_deliveries(
        db_session, receiver_url=synthetic_receiver,
        destination_id="test-receiver", batch_size=1,
    )
    assert first.delivered == 1
    assert _SyntheticReceiver.received[-1]["event_id"] == str(earlier.event_id)
    second = dispatch_pending_deliveries(
        db_session, receiver_url=synthetic_receiver,
        destination_id="test-receiver", batch_size=1,
    )
    assert second.delivered == 1
    assert _SyntheticReceiver.received[-1]["event_id"] == str(later.event_id)


def test_unfinished_earlier_event_blocks_later_event_for_same_aggregate(db_session, synthetic_receiver):
    now = datetime.now(timezone.utc)
    aggregate_id = "blocked-ordering-aggregate"
    _, earlier_delivery = _pending_delivery(
        db_session,
        occurred_at=now,
        aggregate_id=aggregate_id,
    )
    _pending_delivery(
        db_session,
        occurred_at=now + timedelta(seconds=1),
        aggregate_id=aggregate_id,
    )
    # A terminally failed earlier event blocks later events to preserve order.
    earlier_attempt_at = max(now, earlier_delivery.created_at) + timedelta(microseconds=1)
    earlier_delivery.status = "dead_letter"
    earlier_delivery.attempt_count = 1
    earlier_delivery.last_attempt_at = earlier_attempt_at
    earlier_delivery.updated_at = earlier_attempt_at
    earlier_delivery.last_error = "synthetic terminal failure"
    db_session.flush()
    summary = dispatch_pending_deliveries(
        db_session, receiver_url=synthetic_receiver,
        destination_id="test-receiver", batch_size=5,
    )
    assert summary.claimed == 0
    assert _SyntheticReceiver.received == []
