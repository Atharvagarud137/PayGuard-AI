from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Merchant, MerchantStatus
from app.repositories.postgres_merchant_repository import PostgresMerchantRepository


router = APIRouter(prefix="/api/v1/merchants", tags=["Merchants"])


class MerchantCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    merchant_id: str = Field(min_length=1, max_length=255)
    name: str = Field(min_length=1, max_length=255)
    status: MerchantStatus = MerchantStatus.ACTIVE

    @field_validator("merchant_id", "name", mode="before")
    @classmethod
    def normalize_required_text(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("must be a string")
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value


class MerchantUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    status: Optional[MerchantStatus] = None

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("must be a string")
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value


@router.get("", response_model=list[Merchant])
def list_merchants(
    q: Optional[str] = Query(default=None, min_length=1, max_length=255),
    status: Optional[MerchantStatus] = None,
    db: Session = Depends(get_db),
) -> list[Merchant]:
    """Return merchants with optional case-insensitive name/ID search and status filtering."""
    merchants = PostgresMerchantRepository(db).list_all()
    if q is not None:
        needle = q.strip().casefold()
        if not needle:
            raise HTTPException(status_code=422, detail="Search query must not be blank")
        merchants = [
            merchant for merchant in merchants
            if needle in merchant.name.casefold()
            or needle in merchant.merchant_id.casefold()
        ]
    if status is not None:
        merchants = [merchant for merchant in merchants if merchant.status == status]
    return merchants


@router.post("", response_model=Merchant, status_code=201)
def create_merchant(
    request: MerchantCreateRequest,
    db: Session = Depends(get_db),
) -> Merchant:
    """Create a merchant using validated fields and database constraints."""
    repository = PostgresMerchantRepository(db)
    merchant = Merchant(**request.model_dump())
    try:
        repository.add(merchant)
        db.commit()
        return repository.get(merchant.merchant_id) or merchant
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A merchant with this ID already exists",
        ) from exc
    except Exception:
        db.rollback()
        raise


@router.get("/{merchant_id}", response_model=Merchant)
def get_merchant(
    merchant_id: str,
    db: Session = Depends(get_db),
) -> Merchant:
    """Retrieve one merchant by its stable identifier."""
    merchant = PostgresMerchantRepository(db).get(merchant_id)
    if merchant is None:
        raise HTTPException(status_code=404, detail="Merchant not found")
    return merchant


@router.patch("/{merchant_id}", response_model=Merchant)
def update_merchant(
    merchant_id: str,
    request: MerchantUpdateRequest,
    db: Session = Depends(get_db),
) -> Merchant:
    """Update a merchant's editable fields without changing its ID or creation time."""
    changes = request.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(
            status_code=422,
            detail="At least one of name or status must be provided",
        )
    if any(value is None for value in changes.values()):
        raise HTTPException(
            status_code=422,
            detail="Merchant update fields cannot be null",
        )

    repository = PostgresMerchantRepository(db)
    existing = repository.get(merchant_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Merchant not found")

    updated = existing.model_copy(
        update={
            **changes,
            "updated_at": datetime.now(timezone.utc),
        }
    )
    try:
        repository.update(updated)
        db.commit()
        return repository.get(merchant_id) or updated
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Merchant update conflicts with existing data",
        ) from exc
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail="Merchant not found") from exc
    except Exception:
        db.rollback()
        raise
