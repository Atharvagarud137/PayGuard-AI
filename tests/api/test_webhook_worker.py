from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Event, Thread
from uuid import uuid4

import pytest

from app.database_models import WebhookDeliveryDB, WebhookEventDB
from app.services.webhook_worker import (
    calculate_retry_delay,
    dispatch_pending_deliveries,
    validate_local_receiver_url,
)


class _SyntheticReceiver(BaseHTTPRequestHandler):
    received = []
    response_statuses = [202]
    response_gate = None
    accepted_event = None

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length))
        self.__class__.received.append({
            "payload": payload,
            "event_id": self.headers.get("X-PayGuard-Event-ID"),
            "event_type": self.headers.get("X-PayGuard-Event-Type"),
            "signature": self.headers.get("X-PayGuard-Signature"),
        })
        if self.__class__.accepted_event is not None:
            self.__class__.accepted_event.set()
        gate = self.__class__.response_gate
        if gate is not None:
            gate.wait(timeout=5)
        statuses = self.__class__.response_statuses
        status = statuses.pop(0) if len(statuses) > 1 else statuses[0]
        try:
            self.send_response(status)
            self.send_header("Content-Length", "0")
            self.end_headers()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, format, *args):
        return


@pytest.fixture
def synthetic_receiver():
    _SyntheticReceiver.received = []
    _SyntheticReceiver.response_statuses = [202]
    _SyntheticReceiver.response_gate = None
    _SyntheticReceiver.accepted_event = None
    server = ThreadingHTTPServer(("127.0.0.1", 0), _SyntheticReceiver)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/webhooks"
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()


def _pending_delivery(
    db_session, destination_id="test-receiver", *, occurred_at=None, aggregate_id=None,
):
    event_id = str(uuid4())
    event = WebhookEventDB(
        event_id=event_id,
        event_type="payment.authorized",
        schema_version=1,
        aggregate_type="payment_transaction",
        aggregate_id=aggregate_id or str(uuid4()),
        payload_json={
            "transaction_id": str(uuid4()),
            "status": "AUTHORIZED",
            "amount": "25.00",
        },
        occurred_at=occurred_at or datetime.now(timezone.utc),
    )
    delivery = WebhookDeliveryDB(
        delivery_id=str(uuid4()),
        event_id=event_id,
        destination_id=destination_id,
        status="pending",
        attempt_count=0,
    )
    db_session.add(event)
    db_session.flush()
    db_session.add(delivery)
    db_session.flush()
    return event, delivery


def test_worker_posts_event_and_persists_successful_delivery(db_session, synthetic_receiver):
    from app.domain.webhooks import WebhookDeliveryStatus

    event, delivery = _pending_delivery(db_session)
    summary = dispatch_pending_deliveries(
        db_session, receiver_url=synthetic_receiver,
        destination_id="test-receiver", batch_size=5,
    )
    db_session.refresh(delivery)
    assert summary.claimed == 1
    assert summary.delivered == 1
    assert summary.retryable == 0
    assert summary.dead_lettered == 0
    assert delivery.status == WebhookDeliveryStatus.DELIVERED.value
    assert delivery.attempt_count == 1
    assert delivery.last_attempt_at is not None
    assert delivery.delivered_at is not None
    assert delivery.last_error is None
    assert len(_SyntheticReceiver.received) == 1
    received = _SyntheticReceiver.received[0]
    assert received["event_id"] == event.event_id
    assert received["event_type"] == "payment.authorized"
    assert received["payload"]["event_id"] == event.event_id
    assert received["payload"]["payload"]["amount"] == "25.00"


def test_worker_persists_retryable_failure_with_backoff(db_session, synthetic_receiver):
    from app.domain.webhooks import WebhookDeliveryStatus

    _, delivery = _pending_delivery(db_session)
    _SyntheticReceiver.response_statuses = [503]
    base_time = datetime.now(timezone.utc) + timedelta(seconds=1)
    summary = dispatch_pending_deliveries(
        db_session, receiver_url=synthetic_receiver,
        destination_id="test-receiver", initial_backoff_seconds=30,
        max_backoff_seconds=120, clock=lambda: base_time,
    )
    db_session.refresh(delivery)
    assert summary.claimed == 1
    assert summary.retryable == 1
    assert summary.dead_lettered == 0
    assert delivery.status == WebhookDeliveryStatus.RETRYABLE.value
    assert delivery.attempt_count == 1
    assert delivery.last_error == "receiver returned HTTP 503"
    assert delivery.next_attempt_at == base_time + timedelta(seconds=30)
    assert delivery.delivered_at is None


def test_worker_does_not_retry_before_next_attempt_time(db_session, synthetic_receiver):
    _, delivery = _pending_delivery(db_session)
    _SyntheticReceiver.response_statuses = [503]
    base_time = datetime.now(timezone.utc) + timedelta(seconds=1)
    dispatch_pending_deliveries(
        db_session, receiver_url=synthetic_receiver,
        destination_id="test-receiver", initial_backoff_seconds=30,
        clock=lambda: base_time,
    )
    db_session.refresh(delivery)
    due_at = delivery.next_attempt_at
    _SyntheticReceiver.response_statuses = [202]

    early = dispatch_pending_deliveries(
        db_session, receiver_url=synthetic_receiver,
        destination_id="test-receiver",
        clock=lambda: due_at - timedelta(microseconds=1),
    )
    assert early.claimed == 0
    db_session.refresh(delivery)
    assert delivery.attempt_count == 1
    assert delivery.status == "retryable"

    due = dispatch_pending_deliveries(
        db_session, receiver_url=synthetic_receiver,
        destination_id="test-receiver",
        clock=lambda: due_at + timedelta(microseconds=1),
    )
    db_session.refresh(delivery)
    assert due.claimed == 1
    assert due.delivered == 1
    assert delivery.attempt_count == 2
    assert delivery.status == "delivered"


def test_worker_dead_letters_after_maximum_total_attempts(db_session, synthetic_receiver):
    from app.domain.webhooks import WebhookDeliveryStatus

    _, delivery = _pending_delivery(db_session)
    _SyntheticReceiver.response_statuses = [503]
    base_time = datetime.now(timezone.utc) + timedelta(seconds=1)
    first = dispatch_pending_deliveries(
        db_session, receiver_url=synthetic_receiver,
        destination_id="test-receiver", max_attempts=2,
        initial_backoff_seconds=5, clock=lambda: base_time,
    )
    db_session.refresh(delivery)
    assert first.retryable == 1
    due_at = delivery.next_attempt_at

    second = dispatch_pending_deliveries(
        db_session, receiver_url=synthetic_receiver,
        destination_id="test-receiver", max_attempts=2,
        initial_backoff_seconds=5,
        clock=lambda: due_at + timedelta(microseconds=1),
    )
    db_session.refresh(delivery)
    assert second.claimed == 1
    assert second.dead_lettered == 1
    assert second.retryable == 0
    assert delivery.status == WebhookDeliveryStatus.DEAD_LETTER.value
    assert delivery.attempt_count == 2
    assert delivery.next_attempt_at is None
    assert delivery.delivered_at is None
    assert delivery.last_error == "receiver returned HTTP 503"


@pytest.mark.parametrize(
    ("attempt_count", "expected"),
    [(1, 2), (2, 4), (3, 5), (4, 5), (10, 5)],
)
def test_retry_delay_is_exponential_and_capped(attempt_count, expected):
    assert calculate_retry_delay(
        attempt_count,
        initial_backoff_seconds=2,
        max_backoff_seconds=5,
    ) == expected


@pytest.mark.parametrize(
    ("attempt_count", "initial", "maximum"),
    [(0, 1, 2), (1, 0, 2), (1, 3, 2)],
)
def test_retry_delay_rejects_invalid_configuration(attempt_count, initial, maximum):
    with pytest.raises(ValueError):
        calculate_retry_delay(
            attempt_count,
            initial_backoff_seconds=initial,
            max_backoff_seconds=maximum,
        )


def test_worker_does_not_dispatch_without_local_receiver_configuration(db_session):
    _, delivery = _pending_delivery(db_session)
    with pytest.raises(ValueError, match="loopback URL"):
        dispatch_pending_deliveries(
            db_session, receiver_url="https://example.com/webhook",
            destination_id="test-receiver",
        )
    db_session.refresh(delivery)
    assert delivery.status == "pending"
    assert delivery.attempt_count == 0


@pytest.mark.parametrize("url", [
    "https://127.0.0.1/webhooks",
    "http://example.com/webhooks",
    "http://user:password@127.0.0.1/webhooks",
    "http://127.0.0.1/webhooks?target=external",
    "http://127.0.0.1/webhooks#fragment",
])
def test_receiver_url_rejects_non_local_or_ambiguous_targets(url):
    with pytest.raises(ValueError):
        validate_local_receiver_url(url)


def test_worker_does_not_dispatch_other_destinations(db_session, synthetic_receiver):
    from app.domain.webhooks import WebhookDeliveryStatus

    _, unrelated = _pending_delivery(db_session, destination_id="another-receiver")
    _, target = _pending_delivery(db_session, destination_id="test-receiver")
    summary = dispatch_pending_deliveries(
        db_session, receiver_url=synthetic_receiver,
        destination_id="test-receiver",
    )
    db_session.refresh(unrelated)
    db_session.refresh(target)
    assert summary.claimed == 1
    assert target.status == WebhookDeliveryStatus.DELIVERED.value
    assert unrelated.status == WebhookDeliveryStatus.PENDING.value


def test_worker_validates_batch_size_before_claiming(db_session):
    _pending_delivery(db_session)
    with pytest.raises(ValueError, match="batch_size"):
        dispatch_pending_deliveries(
            db_session, receiver_url="http://127.0.0.1:9001/webhooks",
            destination_id="test-receiver", batch_size=0,
        )



def test_duplicate_acceptance_after_lost_ack_is_visible_on_retry(db_session, synthetic_receiver):
    """An accepted event with a failed acknowledgement can be delivered again."""
    _, delivery = _pending_delivery(db_session)
    _SyntheticReceiver.response_statuses = [503, 202]
    first_time = datetime.now(timezone.utc) + timedelta(seconds=1)

    first = dispatch_pending_deliveries(
        db_session, receiver_url=synthetic_receiver, destination_id="test-receiver",
        initial_backoff_seconds=1, clock=lambda: first_time,
    )
    db_session.refresh(delivery)
    due_at = delivery.next_attempt_at
    assert first.claimed == 1 and first.retryable == 1
    assert delivery.status == "retryable"

    second = dispatch_pending_deliveries(
        db_session, receiver_url=synthetic_receiver, destination_id="test-receiver",
        clock=lambda: due_at + timedelta(microseconds=1),
    )
    db_session.refresh(delivery)
    assert second.delivered == 1
    assert delivery.status == "delivered"
    assert delivery.attempt_count == 2
    assert len(_SyntheticReceiver.received) == 2
    assert _SyntheticReceiver.received[0]["event_id"] == _SyntheticReceiver.received[1]["event_id"]
    assert _SyntheticReceiver.received[0]["payload"] == _SyntheticReceiver.received[1]["payload"]


def test_delayed_receiver_ack_is_not_recorded_as_delivered_early(db_session, synthetic_receiver):
    """A gate delays the acknowledgement without sleep-based timing guesses."""
    _, delivery = _pending_delivery(db_session)
    _SyntheticReceiver.response_gate = Event()
    _SyntheticReceiver.accepted_event = Event()
    result = {}
    completed = Event()

    def dispatch():
        try:
            result["summary"] = dispatch_pending_deliveries(
                db_session, receiver_url=synthetic_receiver, destination_id="test-receiver"
            )
        except Exception as exc:
            result["error"] = exc
        finally:
            completed.set()

    thread = Thread(target=dispatch, daemon=True)
    thread.start()
    assert _SyntheticReceiver.accepted_event.wait(timeout=2)
    assert not completed.is_set()
    _SyntheticReceiver.response_gate.set()
    thread.join(timeout=2)

    assert not thread.is_alive()
    assert "error" not in result
    assert result["summary"].delivered == 1
    db_session.refresh(delivery)
    assert delivery.status == "delivered"
    assert delivery.attempt_count == 1


def test_persistent_receiver_failure_dead_letters_without_extra_attempt(db_session, synthetic_receiver):
    _, delivery = _pending_delivery(db_session)
    _SyntheticReceiver.response_statuses = [503]
    now = datetime.now(timezone.utc) + timedelta(seconds=1)

    first = dispatch_pending_deliveries(
        db_session, receiver_url=synthetic_receiver, destination_id="test-receiver",
        max_attempts=2, initial_backoff_seconds=1, clock=lambda: now,
    )
    db_session.refresh(delivery)
    due_at = delivery.next_attempt_at
    assert first.retryable == 1

    second = dispatch_pending_deliveries(
        db_session, receiver_url=synthetic_receiver, destination_id="test-receiver",
        max_attempts=2, clock=lambda: due_at + timedelta(microseconds=1),
    )
    db_session.refresh(delivery)
    assert second.dead_lettered == 1
    assert delivery.status == "dead_letter"
    assert delivery.attempt_count == 2

    third = dispatch_pending_deliveries(
        db_session, receiver_url=synthetic_receiver, destination_id="test-receiver",
        max_attempts=2, clock=lambda: due_at + timedelta(days=1),
    )
    assert third.claimed == 0
    assert len(_SyntheticReceiver.received) == 2
