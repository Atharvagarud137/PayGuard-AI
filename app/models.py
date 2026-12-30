
from datetime import date, datetime, timezone
import re
from decimal import Decimal
from enum import Enum
from typing import List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator


# ============================================================================
# Money Validation
# ============================================================================

def validate_money_amount(value: Decimal) -> Decimal:
    """
    Validate a monetary amount.

    Monetary values must be finite and have no more than two decimal places.
    Decimal is used internally to avoid binary floating-point arithmetic
    errors in payment calculations.
    """
    if not value.is_finite():
        raise ValueError("Monetary amounts must be finite")

    if value.as_tuple().exponent < -2:
        raise ValueError(
            "Monetary amounts must have at most two decimal places"
        )

    return value


class StrictRequestModel(BaseModel):
    """Base class that rejects undeclared request fields."""

    model_config = ConfigDict(extra="forbid")


# ============================================================================
# Card Enums
# ============================================================================

class CardNetwork(str, Enum):
    VISA = "VISA"
    MASTERCARD = "MASTERCARD"
    GENERIC = "GENERIC"


class CardStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    EXPIRED = "EXPIRED"


# ============================================================================
# Transaction Enums
# ============================================================================

class TransactionStatus(str, Enum):
    AUTHORIZED = "AUTHORIZED"
    DECLINED = "DECLINED"
    CAPTURED = "CAPTURED"
    SETTLED = "SETTLED"
    REFUNDED = "REFUNDED"
    PARTIALLY_REFUNDED = "PARTIALLY_REFUNDED"


# ============================================================================
# Audit Enums
# ============================================================================

class AuditEventType(str, Enum):
    """Categories of payment-domain and security audit events."""

    AUTHORIZATION = "AUTHORIZATION"
    CAPTURE = "CAPTURE"
    SETTLEMENT = "SETTLEMENT"
    REFUND = "REFUND"
    SECURITY = "SECURITY"


# ============================================================================
# Card Models
# ============================================================================

class MerchantStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    SUSPENDED = "SUSPENDED"


class Merchant(BaseModel):
    merchant_id: str = Field(min_length=1, max_length=255)
    name: str = Field(min_length=1, max_length=255)
    status: MerchantStatus = MerchantStatus.ACTIVE
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @field_validator("merchant_id", "name", mode="before")
    @classmethod
    def validate_required_text(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("must be a string")
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value


class CardCreateRequest(StrictRequestModel):
    cardholder_name: str
    network: CardNetwork

    initial_balance: Decimal = Field(
        gt=Decimal("0"),
        allow_inf_nan=False,
    )

    expiry_date: str

    @field_validator("cardholder_name", mode="before")
    @classmethod
    def validate_cardholder_name(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Cardholder name must not be blank")
        value = value.strip()
        if len(value) > 255:
            raise ValueError("Cardholder name must be 255 characters or fewer")
        return value

    @field_validator("expiry_date")
    @classmethod
    def validate_expiry_date(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("Expiry date must use YYYY-MM-DD format")
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) is None:
            raise ValueError("Expiry date must use YYYY-MM-DD format")
        try:
            expiry = date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("Expiry date must be a valid calendar date") from exc
        today = date.today()
        if expiry < today:
            raise ValueError("Expiry date cannot be in the past")
        return value

    @field_validator("initial_balance")
    @classmethod
    def validate_initial_balance(cls, value: Decimal) -> Decimal:
        return validate_money_amount(value)


class Card(BaseModel):
    card_id: str = Field(
        default_factory=lambda: str(uuid.uuid4())
    )

    cardholder_name: str

    # The application stores a masked representation, not a real PAN.
    card_number: str

    network: CardNetwork

    balance: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0"),
        allow_inf_nan=False,
    )

    status: CardStatus = CardStatus.ACTIVE

    expiry_date: str

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @field_validator("balance")
    @classmethod
    def validate_balance(cls, value: Decimal) -> Decimal:
        value = validate_money_amount(value)

        if value < Decimal("0"):
            raise ValueError("Card balance cannot be negative")

        return value

    @field_serializer("balance")
    def serialize_balance(self, value: Decimal) -> float:
        """
        Serialize Decimal as a JSON number for API compatibility.

        Internal calculations and persistence continue to use Decimal.
        """
        return float(value)


# ============================================================================
# Transaction Request Models
# ============================================================================

class AuthorizeRequest(StrictRequestModel):
    card_id: str
    amount: Decimal = Field(
        gt=Decimal("0"),
        allow_inf_nan=False,
    )
    merchant_id: str = Field(min_length=1, max_length=255)

    @field_validator("merchant_id", mode="before")
    @classmethod
    def validate_merchant_id(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("Merchant ID must be a string")
        value = value.strip()
        if not value:
            raise ValueError("Merchant ID must not be blank")
        return value

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value: Decimal) -> Decimal:
        return validate_money_amount(value)


class CaptureRequest(StrictRequestModel):
    capture_amount: Decimal = Field(
        gt=Decimal("0"),
        allow_inf_nan=False,
    )

    @field_validator("capture_amount")
    @classmethod
    def validate_capture_amount(cls, value: Decimal) -> Decimal:
        return validate_money_amount(value)


class RefundRequest(StrictRequestModel):
    refund_amount: Decimal = Field(
        gt=Decimal("0"),
        allow_inf_nan=False,
    )

    @field_validator("refund_amount")
    @classmethod
    def validate_refund_amount(cls, value: Decimal) -> Decimal:
        return validate_money_amount(value)


# ============================================================================
# Transaction Event
# ============================================================================

class TransactionEvent(BaseModel):
    status: TransactionStatus

    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    detail: Optional[str] = None
    amount: Optional[Decimal] = Field(
        default=None,
        ge=Decimal("0"),
        allow_inf_nan=False,
    )


# ============================================================================
# Transaction Model
# ============================================================================

class Transaction(BaseModel):
    transaction_id: str = Field(
        default_factory=lambda: str(uuid.uuid4())
    )

    card_id: str

    merchant_id: Optional[str] = None

    authorized_amount: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0"),
        allow_inf_nan=False,
    )

    captured_amount: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0"),
        allow_inf_nan=False,
    )

    settled_amount: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0"),
        allow_inf_nan=False,
    )

    refunded_amount: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0"),
        allow_inf_nan=False,
    )

    status: TransactionStatus

    decline_reason: Optional[str] = None

    history: List[TransactionEvent] = Field(
        default_factory=list
    )

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @field_validator(
        "authorized_amount",
        "captured_amount",
        "settled_amount",
        "refunded_amount",
    )
    @classmethod
    def validate_transaction_amount(cls, value: Decimal) -> Decimal:
        if value < Decimal("0"):
            raise ValueError("Transaction amounts cannot be negative")

        return validate_money_amount(value)

    @field_serializer(
        "authorized_amount",
        "captured_amount",
        "settled_amount",
        "refunded_amount",
    )
    def serialize_amounts(self, value: Decimal) -> float:
        """Serialize monetary values as JSON numbers at the API boundary."""
        return float(value)


# ============================================================================
# Audit Event Model
# ============================================================================

class AuditEvent(BaseModel):
    audit_event_id: str = Field(
        default_factory=lambda: str(uuid.uuid4())
    )

    event_type: AuditEventType

    action: str

    outcome: str

    correlation_id: Optional[str] = None

    transaction_id: Optional[str] = None

    card_id: Optional[str] = None

    merchant_id: Optional[str] = None

    amount: Optional[Decimal] = None

    detail: Optional[str] = None

    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @field_validator("amount")
    @classmethod
    def validate_audit_amount(
            cls,
            value: Optional[Decimal],
    ) -> Optional[Decimal]:
        if value is None:
            return None

        if value < Decimal("0"):
            raise ValueError("Audit monetary amounts cannot be negative")

        return validate_money_amount(value)

    @field_serializer("amount")
    def serialize_amount(
            self,
            value: Optional[Decimal],
    ) -> Optional[float]:
        """Serialize audit monetary values at the API boundary."""
        if value is None:
            return None

        return float(value)
