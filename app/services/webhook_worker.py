"""Bounded webhook dispatcher with exponential retry scheduling.

All deliveries target an explicitly configured loopback receiver. HTTP I/O is
performed outside database row-lock transactions. Retry timing is deterministic
and persisted on each delivery row; the worker only claims retries that are due.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import os
from typing import Callable
from urllib.parse import urlsplit

import httpx
import logging
from sqlalchemy import and_, exists, or_, select
from sqlalchemy.orm import Session, aliased

from app.database import SessionLocal
from app.database_models import WebhookDeliveryDB, WebhookEventDB
from app.domain.webhooks import WebhookDeliveryRecord, WebhookDeliveryStatus
from app.services.webhook_signing import canonical_event_bytes, sign_webhook


logger = logging.getLogger("payguard.webhooks")


@dataclass(frozen=True)
class DispatchSummary:
    claimed: int
    delivered: int
    retryable: int
    dead_lettered: int


def calculate_retry_delay(
    attempt_count: int,
    *,
    initial_backoff_seconds: float = 30.0,
    max_backoff_seconds: float = 900.0,
) -> float:
    """Return capped exponential delay after the just-failed attempt."""
    if not isinstance(attempt_count, int) or isinstance(attempt_count, bool) or attempt_count < 1:
        raise ValueError("attempt_count must be a positive integer")
    if (
        isinstance(initial_backoff_seconds, bool)
        or not isinstance(initial_backoff_seconds, (int, float))
        or initial_backoff_seconds <= 0
    ):
        raise ValueError("initial_backoff_seconds must be positive")
    if (
        isinstance(max_backoff_seconds, bool)
        or not isinstance(max_backoff_seconds, (int, float))
        or max_backoff_seconds < initial_backoff_seconds
    ):
        raise ValueError("max_backoff_seconds must be at least initial_backoff_seconds")
    # Avoid constructing an enormous integer for corrupt/high attempt counts.
    exponent = min(attempt_count - 1, 30)
    return min(float(initial_backoff_seconds) * (2 ** exponent), float(max_backoff_seconds))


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


def _claim_one(db: Session, destination_id: str, *, now: datetime):
    """Claim one pending/due retry for this destination, then commit before HTTP I/O."""
    eligible = or_(
        WebhookDeliveryDB.status == WebhookDeliveryStatus.PENDING.value,
        and_(
            WebhookDeliveryDB.status == WebhookDeliveryStatus.RETRYABLE.value,
            WebhookDeliveryDB.next_attempt_at <= now,
        ),
    )
    prior_delivery = aliased(WebhookDeliveryDB)
    prior_event = aliased(WebhookEventDB)
    earlier_unfinished = exists(
        select(1)
        .select_from(prior_delivery)
        .join(prior_event, prior_event.event_id == prior_delivery.event_id)
        .where(
            prior_delivery.destination_id == destination_id,
            prior_event.aggregate_type == WebhookEventDB.aggregate_type,
            prior_event.aggregate_id == WebhookEventDB.aggregate_id,
            or_(
                prior_event.occurred_at < WebhookEventDB.occurred_at,
                and_(
                    prior_event.occurred_at == WebhookEventDB.occurred_at,
                    prior_event.event_id < WebhookEventDB.event_id,
                ),
            ),
            prior_delivery.status != WebhookDeliveryStatus.DELIVERED.value,
        )
    )
    statement = (
        select(WebhookDeliveryDB, WebhookEventDB)
        .join(WebhookEventDB, WebhookEventDB.event_id == WebhookDeliveryDB.event_id)
        .where(eligible, WebhookDeliveryDB.destination_id == destination_id, ~earlier_unfinished)
        .order_by(WebhookEventDB.occurred_at, WebhookEventDB.event_id, WebhookDeliveryDB.delivery_id)
        .limit(1)
        .with_for_update(of=WebhookDeliveryDB, skip_locked=True)
    )
    result = db.execute(statement).first()
    if result is None:
        db.commit()
        return None

    delivery, event = result
    record = _record_from_row(delivery)
    attempted_at = max(
        now,
        record.updated_at,
        record.next_attempt_at or record.updated_at,
    )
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
    completed_at: datetime,
    max_attempts: int,
    initial_backoff_seconds: float,
    max_backoff_seconds: float,
) -> WebhookDeliveryStatus:
    delivery = db.get(WebhookDeliveryDB, delivery_id)
    if delivery is None:
        raise RuntimeError("Claimed webhook delivery no longer exists")
    record = _record_from_row(delivery)
    completed_at = max(completed_at, record.updated_at)
    if delivered:
        next_record = record.transition_to(
            WebhookDeliveryStatus.DELIVERED,
            at=completed_at,
        )
    elif record.attempt_count >= max_attempts:
        next_record = record.transition_to(
            WebhookDeliveryStatus.DEAD_LETTER,
            at=completed_at,
            error=error or "receiver request failed",
        )
    else:
        delay = calculate_retry_delay(
            record.attempt_count,
            initial_backoff_seconds=initial_backoff_seconds,
            max_backoff_seconds=max_backoff_seconds,
        )
        next_record = record.transition_to(
            WebhookDeliveryStatus.RETRYABLE,
            at=completed_at,
            error=error or "receiver request failed",
            next_attempt_at=completed_at + timedelta(seconds=delay),
        )
    _apply_record(delivery, next_record)
    db.commit()
    return next_record.status


def dispatch_pending_deliveries(
    db: Session,
    *,
    receiver_url: str | None = None,
    destination_id: str = "local-receiver",
    batch_size: int = 10,
    timeout_seconds: float = 5.0,
    max_attempts: int = 5,
    initial_backoff_seconds: float = 30.0,
    max_backoff_seconds: float = 900.0,
    clock: Callable[[], datetime] | None = None,
) -> DispatchSummary:
    """Dispatch pending and due retries with bounded exponential backoff.

    max_attempts counts total HTTP attempts, including the first delivery. Once
    exhausted, the record transitions to dead_letter. A clock can be injected
    for deterministic tests; production defaults to UTC wall-clock time.
    """
    if not isinstance(destination_id, str) or not destination_id or len(destination_id) > 128:
        raise ValueError("destination_id must contain 1 to 128 characters")
    if not isinstance(batch_size, int) or isinstance(batch_size, bool) or not 1 <= batch_size <= 100:
        raise ValueError("batch_size must be between 1 and 100")
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or not 0 < timeout_seconds <= 30:
        raise ValueError("timeout_seconds must be greater than 0 and at most 30")
    if not isinstance(max_attempts, int) or isinstance(max_attempts, bool) or not 1 <= max_attempts <= 10:
        raise ValueError("max_attempts must be between 1 and 10")
    # Validate retry parameters before claiming any database rows.
    calculate_retry_delay(
        1,
        initial_backoff_seconds=initial_backoff_seconds,
        max_backoff_seconds=max_backoff_seconds,
    )
    configured_url = receiver_url or os.getenv("PAYGUARD_WEBHOOK_RECEIVER_URL")
    signing_secret = os.getenv("PAYGUARD_WEBHOOK_SIGNING_SECRET")
    if not signing_secret and os.getenv("PAYGUARD_ENV") == "test":
        signing_secret = "payguard-synthetic-ci-signing-key-v1"
    if not signing_secret or len(signing_secret.encode("utf-8")) < 16:
        raise ValueError("PAYGUARD_WEBHOOK_SIGNING_SECRET must contain at least 16 bytes")
    target = validate_local_receiver_url(configured_url or "")
    now_fn = clock or (lambda: datetime.now(timezone.utc))

    claimed = delivered = retryable = dead_lettered = 0
    with httpx.Client(timeout=httpx.Timeout(timeout_seconds), follow_redirects=False) as client:
        while claimed < batch_size:
            now = now_fn()
            if now.tzinfo is None or now.utcoffset() is None:
                raise ValueError("clock must return timezone-aware datetimes")
            claimed_delivery = _claim_one(db, destination_id, now=now)
            if claimed_delivery is None:
                break
            delivery, envelope = claimed_delivery
            claimed += 1
            try:
                body = canonical_event_bytes(envelope)
                response = client.post(
                    target,
                    content=body,
                    headers={
                        "Content-Type": "application/json",
                        "X-PayGuard-Event-ID": envelope["event_id"],
                        "X-PayGuard-Event-Type": envelope["event_type"],
                        "X-PayGuard-Signature": sign_webhook(body, signing_secret),
                    },
                )
                if 200 <= response.status_code < 300:
                    outcome = _persist_outcome(
                        db, delivery.delivery_id, delivered=True,
                        completed_at=now_fn(), max_attempts=max_attempts,
                        initial_backoff_seconds=initial_backoff_seconds,
                        max_backoff_seconds=max_backoff_seconds,
                    )
                    delivered += 1
                else:
                    outcome = _persist_outcome(
                        db, delivery.delivery_id, delivered=False,
                        error=f"receiver returned HTTP {response.status_code}",
                        completed_at=now_fn(), max_attempts=max_attempts,
                        initial_backoff_seconds=initial_backoff_seconds,
                        max_backoff_seconds=max_backoff_seconds,
                    )
                    if outcome == WebhookDeliveryStatus.DEAD_LETTER:
                        dead_lettered += 1
                    else:
                        retryable += 1
            except httpx.HTTPError as exc:
                outcome = _persist_outcome(
                    db, delivery.delivery_id, delivered=False,
                    error=f"receiver request failed ({type(exc).__name__})",
                    completed_at=now_fn(), max_attempts=max_attempts,
                    initial_backoff_seconds=initial_backoff_seconds,
                    max_backoff_seconds=max_backoff_seconds,
                )
                if outcome == WebhookDeliveryStatus.DEAD_LETTER:
                    dead_lettered += 1
                else:
                    retryable += 1

            logger.info(
                "webhook_delivery_complete correlation_id=%r event_id=%s "
                "delivery_id=%s outcome=%s attempt_count=%s",
                envelope.get("correlation_id") or "unavailable",
                envelope["event_id"],
                delivery.delivery_id,
                outcome.value,
                delivery.attempt_count,
            )

    return DispatchSummary(
        claimed=claimed,
        delivered=delivered,
        retryable=retryable,
        dead_lettered=dead_lettered,
    )


def run_worker_once(
    *,
    receiver_url: str | None = None,
    destination_id: str = "local-receiver",
    batch_size: int = 10,
    max_attempts: int = 5,
    initial_backoff_seconds: float = 30.0,
    max_backoff_seconds: float = 900.0,
) -> DispatchSummary:
    """Open one database session and dispatch one bounded batch."""
    with SessionLocal() as db:
        return dispatch_pending_deliveries(
            db,
            receiver_url=receiver_url,
            destination_id=destination_id,
            batch_size=batch_size,
            max_attempts=max_attempts,
            initial_backoff_seconds=initial_backoff_seconds,
            max_backoff_seconds=max_backoff_seconds,
        )


def main() -> None:
    summary = run_worker_once()
    print(
        "Webhook dispatch complete: "
        f"claimed={summary.claimed}, delivered={summary.delivered}, "
        f"retryable={summary.retryable}, dead_lettered={summary.dead_lettered}"
    )


if __name__ == "__main__":
    main()
