"""Typed webhook event and delivery contracts for synthetic integrations.

This module defines inert schemas and lifecycle transitions only. It does not
dispatch HTTP requests or execute delivery attempts.
"""
from datetime import datetime, timezone
from enum import Enum
import json
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


_BLOCKED_PAYLOAD_TOKENS = (
    "primary_account_number", "cvv", "cvc", "cardnumber", "card_number", "password",
    "secret", "api_key", "credential", "raw_request", "raw_response",
)
_MAX_PAYLOAD_BYTES = 32 * 1024


class WebhookModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class WebhookEventType(str, Enum):
    PAYMENT_AUTHORIZED = "payment.authorized"
    PAYMENT_DECLINED = "payment.declined"
    PAYMENT_CAPTURED = "payment.captured"
    PAYMENT_SETTLED = "payment.settled"
    PAYMENT_REFUNDED = "payment.refunded"


class WebhookDeliveryStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    DELIVERED = "delivered"
    RETRYABLE = "retryable"
    DEAD_LETTER = "dead_letter"


def _validate_aware(value: datetime, field_name: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field_name} must be timezone-aware")
    return value


def _validate_payload_value(value: Any, path: str = "payload") -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str) or not key.strip():
                raise ValueError(f"{path} keys must be non-empty strings")
            normalized = key.lower().replace("-", "_").replace(".", "_")
            if normalized == "pan" or any(token in normalized for token in _BLOCKED_PAYLOAD_TOKENS):
                raise ValueError(f"{path} contains a prohibited sensitive field")
            _validate_payload_value(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _validate_payload_value(item, f"{path}[{index}]")
    elif value is None or type(value) in {str, int, float, bool}:
        if isinstance(value, float) and (value != value or value in (float("inf"), float("-inf"))):
            raise ValueError(f"{path} must contain finite numbers")
    else:
        raise ValueError(f"{path} must contain JSON-compatible values")


class WebhookEvent(WebhookModel):
    event_id: UUID = Field(default_factory=uuid4)
    event_type: WebhookEventType
    schema_version: int = Field(default=1, ge=1)
    aggregate_type: str = Field(min_length=1, max_length=50, pattern=r"^[a-z][a-z0-9_.-]*$")
    aggregate_id: str = Field(min_length=1, max_length=128)
    payload: dict[str, Any]
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    correlation_id: str | None = Field(default=None, max_length=128)

    @field_validator("occurred_at")
    @classmethod
    def validate_occurred_at(cls, value: datetime) -> datetime:
        return _validate_aware(value, "occurred_at")

    @field_validator("payload")
    @classmethod
    def validate_payload(cls, value: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(value, dict):
            raise ValueError("payload must be a JSON object")
        _validate_payload_value(value)
        try:
            encoded = json.dumps(value, allow_nan=False, separators=(",", ":"), ensure_ascii=False)
        except (TypeError, ValueError) as exc:
            raise ValueError("payload must be JSON-compatible") from exc
        if len(encoded.encode("utf-8")) > _MAX_PAYLOAD_BYTES:
            raise ValueError("payload must not exceed 32768 bytes")
        return value


class WebhookDeliveryRecord(WebhookModel):
    delivery_id: UUID = Field(default_factory=uuid4)
    event_id: UUID
    destination_id: str = Field(min_length=1, max_length=128)
    status: WebhookDeliveryStatus = WebhookDeliveryStatus.PENDING
    attempt_count: int = Field(default=0, ge=0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_attempt_at: datetime | None = None
    next_attempt_at: datetime | None = None
    delivered_at: datetime | None = None
    last_error: str | None = Field(default=None, max_length=1000)

    @field_validator("created_at", "updated_at", "last_attempt_at", "next_attempt_at", "delivered_at")
    @classmethod
    def validate_timestamps(cls, value: datetime | None) -> datetime | None:
        if value is not None:
            return _validate_aware(value, "delivery timestamp")
        return value

    @model_validator(mode="after")
    def validate_lifecycle(self):
        if self.updated_at < self.created_at:
            raise ValueError("updated_at must not precede created_at")
        if self.status == WebhookDeliveryStatus.PENDING:
            valid = self.attempt_count == 0 and self.last_attempt_at is None and self.next_attempt_at is None and self.delivered_at is None and self.last_error is None
        elif self.status == WebhookDeliveryStatus.IN_PROGRESS:
            valid = self.attempt_count >= 1 and self.last_attempt_at is not None and self.next_attempt_at is None and self.delivered_at is None and self.last_error is None
        elif self.status == WebhookDeliveryStatus.DELIVERED:
            valid = self.attempt_count >= 1 and self.last_attempt_at is not None and self.delivered_at is not None and self.next_attempt_at is None and self.last_error is None
        elif self.status == WebhookDeliveryStatus.RETRYABLE:
            valid = self.attempt_count >= 1 and self.last_attempt_at is not None and self.next_attempt_at is not None and self.delivered_at is None and bool(self.last_error)
        else:
            valid = self.attempt_count >= 1 and self.last_attempt_at is not None and self.next_attempt_at is None and self.delivered_at is None and bool(self.last_error)
        if not valid:
            raise ValueError(f"timestamps and error fields are inconsistent with {self.status.value} status")
        if self.last_attempt_at is not None and self.last_attempt_at < self.created_at:
            raise ValueError("last_attempt_at must not precede created_at")
        if self.delivered_at is not None and self.delivered_at < self.last_attempt_at:
            raise ValueError("delivered_at must not precede last_attempt_at")
        if self.next_attempt_at is not None and self.next_attempt_at < self.last_attempt_at:
            raise ValueError("next_attempt_at must not precede last_attempt_at")
        return self

    def transition_to(
        self,
        status: WebhookDeliveryStatus,
        *,
        at: datetime,
        error: str | None = None,
        next_attempt_at: datetime | None = None,
    ) -> "WebhookDeliveryRecord":
        """Return a validated next state; callers persist it in their transaction."""
        at = _validate_aware(at, "transition timestamp")
        if at < self.updated_at:
            raise ValueError("transition timestamp must not precede updated_at")
        if self.status == WebhookDeliveryStatus.RETRYABLE and self.next_attempt_at is not None and at < self.next_attempt_at:
            raise ValueError("retry transition must not precede next_attempt_at")
        allowed = {
            WebhookDeliveryStatus.PENDING: {WebhookDeliveryStatus.IN_PROGRESS},
            WebhookDeliveryStatus.IN_PROGRESS: {
                WebhookDeliveryStatus.DELIVERED,
                WebhookDeliveryStatus.RETRYABLE,
                WebhookDeliveryStatus.DEAD_LETTER,
            },
            WebhookDeliveryStatus.RETRYABLE: {
                WebhookDeliveryStatus.IN_PROGRESS,
                WebhookDeliveryStatus.DEAD_LETTER,
            },
            WebhookDeliveryStatus.DELIVERED: set(),
            WebhookDeliveryStatus.DEAD_LETTER: set(),
        }
        if status not in allowed[self.status]:
            raise ValueError(f"invalid webhook delivery transition: {self.status.value} -> {status.value}")
        changes: dict[str, Any] = {"status": status, "updated_at": at}
        if status == WebhookDeliveryStatus.IN_PROGRESS:
            changes.update(attempt_count=self.attempt_count + 1, last_attempt_at=at,
                           next_attempt_at=None, delivered_at=None, last_error=None)
        elif status == WebhookDeliveryStatus.DELIVERED:
            changes.update(delivered_at=at, next_attempt_at=None, last_error=None)
        elif status == WebhookDeliveryStatus.RETRYABLE:
            if not error or next_attempt_at is None:
                raise ValueError("retryable delivery requires an error and next_attempt_at")
            _validate_aware(next_attempt_at, "next_attempt_at")
            changes.update(last_error=error[:1000], next_attempt_at=next_attempt_at, delivered_at=None)
        elif status == WebhookDeliveryStatus.DEAD_LETTER:
            if not error:
                raise ValueError("dead-letter delivery requires an error")
            changes.update(last_error=error[:1000], next_attempt_at=None, delivered_at=None)
        return WebhookDeliveryRecord.model_validate({**self.model_dump(), **changes})
