from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread
from uuid import uuid4

import pytest

from app.database_models import WebhookDeliveryDB, WebhookEventDB
from app.services.webhook_worker import (
    dispatch_pending_deliveries,
    validate_local_receiver_url,
)


class _SyntheticReceiver(BaseHTTPRequestHandler):
    received = []
    response_status = 202

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length))
        self.__class__.received.append({
            "payload": payload,
            "event_id": self.headers.get("X-PayGuard-Event-ID"),
            "event_type": self.headers.get("X-PayGuard-Event-Type"),
        })
        self.send_response(self.__class__.response_status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, format, *args):
        return


@pytest.fixture
def synthetic_receiver():
    _SyntheticReceiver.received = []
    _SyntheticReceiver.response_status = 202
    server = ThreadingHTTPServer(("127.0.0.1", 0), _SyntheticReceiver)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/webhooks"
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()


def _pending_delivery(db_session):
    event_id = str(uuid4())
    event = WebhookEventDB(
        event_id=event_id,
        event_type="payment.authorized",
        schema_version=1,
        aggregate_type="payment_transaction",
        aggregate_id=str(uuid4()),
        payload_json={
            "transaction_id": str(uuid4()),
            "status": "AUTHORIZED",
            "amount": "25.00",
        },
        occurred_at=datetime.now(timezone.utc),
    )
    delivery = WebhookDeliveryDB(
        delivery_id=str(uuid4()),
        event_id=event_id,
        destination_id="local-receiver",
        status="pending",
        attempt_count=0,
    )
    db_session.add(event)
    db_session.flush()
    db_session.add(delivery)
    db_session.flush()
    return event, delivery


def test_worker_posts_event_and_persists_successful_delivery(
    db_session,
    synthetic_receiver,
):
    from app.domain.webhooks import WebhookDeliveryStatus

    event, delivery = _pending_delivery(db_session)

    summary = dispatch_pending_deliveries(
        db_session,
        receiver_url=synthetic_receiver,
        batch_size=5,
    )

    db_session.refresh(delivery)
    assert summary.claimed == 1
    assert summary.delivered == 1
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


def test_worker_persists_non_success_response_without_retrying(
    db_session,
    synthetic_receiver,
):
    from app.domain.webhooks import WebhookDeliveryStatus

    _, delivery = _pending_delivery(db_session)
    _SyntheticReceiver.response_status = 503

    summary = dispatch_pending_deliveries(
        db_session,
        receiver_url=synthetic_receiver,
    )

    db_session.refresh(delivery)
    assert summary.claimed == 1
    assert summary.delivered == 0
    assert summary.dead_lettered == 1
    assert delivery.status == WebhookDeliveryStatus.DEAD_LETTER.value
    assert delivery.attempt_count == 1
    assert delivery.last_error == "receiver returned HTTP 503"
    assert delivery.delivered_at is None


def test_worker_does_not_dispatch_without_local_receiver_configuration(db_session):
    _, delivery = _pending_delivery(db_session)

    with pytest.raises(ValueError, match="local webhook receiver"):
        dispatch_pending_deliveries(db_session, receiver_url="https://example.com/webhook")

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


def test_worker_validates_batch_size_before_claiming(db_session):
    _pending_delivery(db_session)
    with pytest.raises(ValueError, match="batch_size"):
        dispatch_pending_deliveries(
            db_session,
            receiver_url="http://127.0.0.1:9001/webhooks",
            batch_size=0,
        )
