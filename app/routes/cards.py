from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.domain.card_expiry import parse_card_expiry_date
from app.models import Card, CardStatus
from app.repositories.postgres_card_repository import PostgresCardRepository

router = APIRouter(prefix="/api/v1/cards", tags=["Cards"])


class CardStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: CardStatus

    @field_validator("status")
    @classmethod
    def reject_manual_expired_status(cls, value: CardStatus) -> CardStatus:
        if value == CardStatus.EXPIRED:
            raise ValueError("EXPIRED is derived from the expiry date and cannot be set manually")
        return value


def _apply_derived_expiry_status(card: Card) -> Card:
    """Expose expired cards consistently without mutating persistence on reads."""
    if parse_card_expiry_date(card.expiry_date) < date.today():
        card.status = CardStatus.EXPIRED
    return card


@router.get("", response_model=list[Card])
def list_cards(db: Session = Depends(get_db)) -> list[Card]:
    cards = PostgresCardRepository(db).list_all()
    return [_apply_derived_expiry_status(card) for card in cards]


@router.get("/{card_id}", response_model=Card)
def get_card(card_id: str, db: Session = Depends(get_db)) -> Card:
    card = PostgresCardRepository(db).get(card_id)
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")
    return _apply_derived_expiry_status(card)


@router.patch("/{card_id}/status", response_model=Card)
def update_card_status(
    card_id: str,
    request: CardStatusUpdateRequest,
    db: Session = Depends(get_db),
) -> Card:
    repository = PostgresCardRepository(db)
    card = repository.get_for_update(card_id)
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")
    if parse_card_expiry_date(card.expiry_date) < date.today():
        raise HTTPException(status_code=409, detail="Expired cards cannot be reactivated; issue a replacement card")
    card.status = request.status
    try:
        repository.update(card)
        db.commit()
        return repository.get(card_id) or card
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Card status update conflicted with stored data") from exc
    except Exception:
        db.rollback()
        raise
