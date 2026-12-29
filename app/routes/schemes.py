"""Read-only API for the validated payment scheme catalogue."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.database_models import PaymentSchemeDB

router = APIRouter(prefix="/api/v1/schemes", tags=["Payment Schemes"])

NetworkCode = Literal["VISA", "MASTERCARD", "RUPAY"]
CardType = Literal["DEBIT", "CREDIT"]
MarketScope = Literal["GLOBAL", "REGIONAL", "DOMESTIC"]
FundingModel = Literal["BANK_ACCOUNT", "CREDIT_LINE"]
SchemeStatus = Literal["ACTIVE", "INACTIVE"]
TransactionType = Literal["PURCHASE", "REFUND", "REVERSAL", "AUTHORIZATION_HOLD"]


class SchemeConfiguration(BaseModel):
    """Validated, read-only configuration payload stored as JSONB."""

    model_config = ConfigDict(extra="forbid")

    transaction_types: list[TransactionType] = Field(min_length=1, max_length=8)
    notes: str = Field(min_length=1, max_length=500)

    @field_validator("notes")
    @classmethod
    def validate_notes(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("configuration notes must not be blank")
        return value

    @field_validator("transaction_types")
    @classmethod
    def validate_transaction_types(
        cls, value: list[TransactionType]
    ) -> list[TransactionType]:
        if len(value) != len(set(value)):
            raise ValueError("transaction_types must not contain duplicates")
        return value


class PaymentSchemeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    scheme_id: str = Field(min_length=1, max_length=64)
    scheme_name: str = Field(min_length=1, max_length=120)
    network_code: NetworkCode
    card_type: CardType
    market_scope: MarketScope
    primary_region: str = Field(min_length=2, max_length=16)
    funding_model: FundingModel
    supports_domestic: bool
    supports_international: bool
    status: SchemeStatus
    configuration: SchemeConfiguration

    @field_validator("scheme_id", "scheme_name", "primary_region")
    @classmethod
    def validate_nonblank_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("scheme text fields must not be blank")
        return value

    @model_validator(mode="after")
    def validate_scheme_consistency(self) -> "PaymentSchemeResponse":
        expected_funding = (
            "BANK_ACCOUNT" if self.card_type == "DEBIT" else "CREDIT_LINE"
        )
        if self.funding_model != expected_funding:
            raise ValueError("funding_model must match card_type")
        if self.market_scope == "GLOBAL" and self.primary_region != "GLOBAL":
            raise ValueError("GLOBAL schemes must use GLOBAL as primary_region")
        if self.market_scope != "GLOBAL" and self.primary_region == "GLOBAL":
            raise ValueError("Non-global schemes must specify a primary region")
        if self.market_scope == "DOMESTIC" and self.supports_international:
            raise ValueError("DOMESTIC schemes cannot advertise international support")
        return self


@router.get("", response_model=list[PaymentSchemeResponse])
def list_payment_schemes(
    card_type: CardType | None = Query(default=None),
    network: NetworkCode | None = Query(default=None),
    status: Literal["ACTIVE", "INACTIVE", "ALL"] = Query(default="ACTIVE"),
    db: Session = Depends(get_db),
) -> list[PaymentSchemeDB]:
    statement = select(PaymentSchemeDB)
    if card_type:
        statement = statement.where(PaymentSchemeDB.card_type == card_type)
    if network:
        statement = statement.where(PaymentSchemeDB.network_code == network)
    if status != "ALL":
        statement = statement.where(PaymentSchemeDB.status == status)
    statement = statement.order_by(
        PaymentSchemeDB.network_code,
        PaymentSchemeDB.card_type,
        PaymentSchemeDB.scheme_id,
    )
    return list(db.execute(statement).scalars().all())


@router.get("/{scheme_id}", response_model=PaymentSchemeResponse)
def get_payment_scheme(
    scheme_id: str, db: Session = Depends(get_db)
) -> PaymentSchemeDB:
    scheme = db.get(PaymentSchemeDB, scheme_id)
    if scheme is None:
        raise HTTPException(status_code=404, detail="Payment scheme not found")
    return scheme
