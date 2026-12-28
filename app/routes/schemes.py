"""Read-only API for the payment scheme catalogue."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.database_models import PaymentSchemeDB

router = APIRouter(prefix="/api/v1/schemes", tags=["Payment Schemes"])


class PaymentSchemeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    scheme_id: str
    scheme_name: str
    network_code: str
    card_type: str
    market_scope: str
    primary_region: str
    funding_model: str
    supports_domestic: bool
    supports_international: bool
    status: str
    configuration: dict


@router.get("", response_model=list[PaymentSchemeResponse])
def list_payment_schemes(
    card_type: Optional[str] = Query(default=None, pattern="^(DEBIT|CREDIT)$"),
    network: Optional[str] = Query(default=None, min_length=2, max_length=40),
    status: str = Query(default="ACTIVE", pattern="^(ACTIVE|INACTIVE|ALL)$"),
    db: Session = Depends(get_db),
) -> list[PaymentSchemeDB]:
    statement = select(PaymentSchemeDB)
    if card_type:
        statement = statement.where(PaymentSchemeDB.card_type == card_type)
    if network:
        statement = statement.where(PaymentSchemeDB.network_code == network.strip().upper())
    if status != "ALL":
        statement = statement.where(PaymentSchemeDB.status == status)
    statement = statement.order_by(PaymentSchemeDB.network_code, PaymentSchemeDB.card_type, PaymentSchemeDB.scheme_id)
    return list(db.execute(statement).scalars().all())


@router.get("/{scheme_id}", response_model=PaymentSchemeResponse)
def get_payment_scheme(scheme_id: str, db: Session = Depends(get_db)) -> PaymentSchemeDB:
    scheme = db.get(PaymentSchemeDB, scheme_id)
    if scheme is None:
        raise HTTPException(status_code=404, detail="Payment scheme not found")
    return scheme
