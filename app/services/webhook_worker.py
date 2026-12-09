"""Single-pass dispatcher for the synthetic webhook outbox.

This worker handles first delivery attempts only. Retry scheduling and bounded
backoff are Day 20 scope. Failed first attempts are marked retryable with an
immediately eligible timestamp; this worker does not pick them up again.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import os
from urllib.parse import urlsplit

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.database_models import WebhookDeliveryDB, WebhookEventDB
from app.domain.webhooks import WebhookDeliveryRecord, WebhookDeliveryStatus


@dataclass(frozen=True)
class DispatchSummary:
    claimed: int
    delivered: int
    retryable: int


def validate_local_receiver_url(value: str) -> str:
    """Accept only explicit HTTP loopback URLs; this worker must not call the internet."""
    if not isinstance(value, str) or not value or len(value) > 2048:
        raise ValueError("A local webhook receiver URL is required")
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Webhook receiver URL is invalid") from exc
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or not parsed.path.startswith("/")
        or (port is not None and not 1 <= port <= 65535)
    ):
        raise ValueError("Webhook receiver must be an HTTP loopback URL without credentials or query parameters")
    return value


def _record_from_row(row: WebhookDeliveryDB) -> WebhookDeliveryRecord:
    return WebhookDeliveryRecord(
        delivery_id=row.delivery_id,
        event_id=row.event_id,
        destination_id=row.destination_id,
        status=WebhookDeliveryStatus(row.status),
        attempt_count=row.attempt_count,
        created_at=row.created_at,
        updated_at=row.updated_at,
        last_attempt_at=row.last_attempt_at,
        next_attempt_at=row.next_attempt_at,
        delivered_at=row.delivered_at,
        last_error=row.last_error,
    )


def _apply_record(row: WebhookDeliveryDB, record: WebhookDeliveryRecord) -> None:
    row.status = record.status.value
    row.attempt_count = record.attempt_count
    row.updated_at = record.updated_at
    row.last_attempt_at = record.last_attempt_at
    row.next_attempt_at = record.next_attempt_at
    row.delivered_at = record.delivered_at
    row.last_error = record.last_error


def _claim_one(db: Session, destination_id: str):
    """Claim one pending delivery for this destination, then commit before HTTP I/O."""
    statement = (
        select(WebhookDeliveryDB, WebhookEventDB)
        .join(WebhookEventDB, WebhookEventDB.event_id == WebhookDeliveryDB.event_id)
        .where(
            WebhookDeliveryDB.status == WebhookDeliveryStatus.PENDING.value,
            WebhookDeliveryDB.destination_id == destination_id,
        )
        .order_by(WebhookDeliveryDB.created_at, WebhookDeliveryDB.delivery_id)
        .limit(1)
        .with_for_update(of=WebhookDeliveryDB, skip_locked=True)
    )
    result = db.execute(statement).first()
    if result is None:
        db.commit()
        return None

    delivery, event = result
    record = _record_from_row(delivery)
    attempted_at = max(datetime.now(timezone.utc), record.updated_at)
    in_progress = record.transition_to(
        WebhookDeliveryStatus.IN_PROGRESS,
        at=attempted_at,
    )
    _apply_record(delivery, in_progress)
    event_envelope = {
        "event_id": event.event_id,
        "event_type": event.event_type,
        "schema_version": event.schema_version,
        "aggregate_type": event.aggregate_type,
        "aggregate_id": event.aggregate_id,
        "occurred_at": event.occurred_at.isoformat(),
        "correlation_id": event.correlation_id,
        "payload": event.payload_json,
    }
    db.commit()
    return delivery, event_envelope


def _persist_outcome(
    db: Session,
    delivery_id: str,
    *,
    delivered: bool,
    error: str | None = None,
) -> None:
    delivery = db.get(WebhookDeliveryDB, delivery_id)
    if delivery is None:
        raise RuntimeError("Claimed webhook delivery no longer exists")
    record = _record_from_row(delivery)
    completed_at = max(datetime.now(timezone.utc), record.updated_at)
    if delivered:
        next_record = record.transition_to(
            WebhookDeliveryStatus.DELIVERED,
            at=completed_at,
        )
    else:
        next_record = record.transition_to(
            WebhookDeliveryStatus.RETRYABLE,
            at=completed_at,
            error=error or "receiver request failed",
            next_attempt_at=completed_at,
        )
    _apply_record(delivery, next_record)
    db.commit()


def dispatch_pending_deliveries(
    db: Session,
    *,
    receiver_url: str | None = None,
    destination_id: str = "local-receiver",
    batch_size: int = 10,
    timeout_seconds: float = 5.0,
) -> DispatchSummary:
    """Dispatch a bounded batch for one destination to a configured local receiver.

    A delivery is committed as in_progress before network I/O. The HTTP request
    is outside the database transaction; the final outcome is committed
    separately. This avoids holding row locks while waiting on the receiver.
    """
    if not isinstance(destination_id, str) or not destination_id or len(destination_id) > 128:
        raise ValueError("destination_id must contain 1 to 128 characters")
    if not isinstance(batch_size, int) or isinstance(batch_size, bool) or not 1 <= batch_size <= 100:
        raise ValueError("batch_size must be between 1 and 100")
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or not 0 < timeout_seconds <= 30:
        raise ValueError("timeout_seconds must be greater than 0 and at most 30")
    configured_url = receiver_url or os.getenv("PAYGUARD_WEBHOOK_RECEIVER_URL")
    target = validate_local_receiver_url(configured_url or "")

    claimed = delivered = retryable = 0
    with httpx.Client(timeout=httpx.Timeout(timeout_seconds), follow_redirects=False) as client:
        while claimed < batch_size:
            claimed_delivery = _claim_one(db, destination_id)
            if claimed_delivery is None:
                break
            delivery, envelope = claimed_delivery
            claimed += 1
            try:
                response = client.post(
                    target,
                    json=envelope,
                    headers={
                        "Content-Type": "application/json",
                        "X-PayGuard-Event-ID": envelope["event_id"],
                        "X-PayGuard-Event-Type": envelope["event_type"],
                    },
                )
                if 200 <= response.status_code < 300:
                    _persist_outcome(db, delivery.delivery_id, delivered=True)
                    delivered += 1
                else:
                    _persist_outcome(
                        db,
                        delivery.delivery_id,
                        delivered=False,
                        error=f"receiver returned HTTP {response.status_code}",
                    )
                    retryable += 1
            except httpx.HTTPError as exc:
                # Do not persist exception text: it can contain a URL or other
                # configuration detail. Retry/backoff is deliberately Day 20.
                _persist_outcome(
                    db,
                    delivery.delivery_id,
                    delivered=False,
                    error=f"receiver request failed ({type(exc).__name__})",
                )
                retryable += 1

    return DispatchSummary(
        claimed=claimed,
        delivered=delivered,
        retryable=retryable,
    )


def run_worker_once(
    *,
    receiver_url: str | None = None,
    destination_id: str = "local-receiver",
    batch_size: int = 10,
) -> DispatchSummary:
    """Open one database session and dispatch one bounded batch."""
    with SessionLocal() as db:
        return dispatch_pending_deliveries(
            db,
            receiver_url=receiver_url,
            destination_id=destination_id,
            batch_size=batch_size,
        )


def main() -> None:
    summary = run_worker_once()
    print(
        "Webhook dispatch complete: "
        f"claimed={summary.claimed}, delivered={summary.delivered}, "
        f"retryable={summary.retryable}"
    )


if __name__ == "__main__":
    main()
