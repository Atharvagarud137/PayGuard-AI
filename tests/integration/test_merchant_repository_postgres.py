
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Merchant, MerchantStatus
from app.repositories.postgres_merchant_repository import (
    PostgresMerchantRepository,
)


def make_merchant(
    merchant_id: str | None = None,
    name: str = "Integration Test Merchant",
    status: MerchantStatus = MerchantStatus.ACTIVE,
    created_at: datetime | None = None,
) -> Merchant:
    return Merchant(
        merchant_id=merchant_id or f"mrc_integration_{uuid4().hex}",
        name=name,
        status=status,
        created_at=created_at or datetime.now(timezone.utc),
    )


def test_postgres_add_and_get(db_session: Session):
    repo = PostgresMerchantRepository(db_session)
    merchant = make_merchant()

    repo.add(merchant)

    fetched = repo.get(merchant.merchant_id)

    assert fetched is not None
    assert fetched.merchant_id == merchant.merchant_id
    assert fetched.name == merchant.name
    assert fetched.status is MerchantStatus.ACTIVE


def test_postgres_list_all_is_deterministic(db_session: Session):
    repo = PostgresMerchantRepository(db_session)

    timestamp = datetime.now(timezone.utc)

    first = make_merchant(
        merchant_id=f"mrc_order_a_{uuid4().hex}",
        created_at=timestamp,
    )
    second = make_merchant(
        merchant_id=f"mrc_order_b_{uuid4().hex}",
        created_at=timestamp,
    )
    earlier = make_merchant(
        merchant_id=f"mrc_order_earlier_{uuid4().hex}",
        created_at=timestamp - timedelta(minutes=1),
    )

    repo.add(second)
    repo.add(first)
    repo.add(earlier)

    result = repo.list_all()
    result_ids = [item.merchant_id for item in result]

    expected_ids = sorted(
        [first.merchant_id, second.merchant_id]
    )
    expected_ids = [earlier.merchant_id] + expected_ids

    positions = [result_ids.index(item) for item in expected_ids]

    assert positions == sorted(positions)


def test_postgres_update_preserves_created_at(db_session: Session):
    repo = PostgresMerchantRepository(db_session)
    merchant = make_merchant()

    repo.add(merchant)

    updated = merchant.model_copy(
        update={
            "name": "Updated Integration Merchant",
            "status": MerchantStatus.SUSPENDED,
            "updated_at": datetime.now(timezone.utc),
        }
    )

    repo.update(updated)

    fetched = repo.get(merchant.merchant_id)

    assert fetched is not None
    assert fetched.name == "Updated Integration Merchant"
    assert fetched.status is MerchantStatus.SUSPENDED
    assert fetched.created_at == merchant.created_at
    assert fetched.updated_at == updated.updated_at


def test_postgres_duplicate_merchant_id_raises_integrity_error(
    db_session: Session,
):
    repo = PostgresMerchantRepository(db_session)
    merchant = make_merchant()

    repo.add(merchant)

    with pytest.raises(IntegrityError):
        repo.add(merchant)

    db_session.rollback()


def test_postgres_update_unknown_merchant_raises_value_error(
    db_session: Session,
):
    repo = PostgresMerchantRepository(db_session)

    with pytest.raises(ValueError, match="does not exist"):
        repo.update(make_merchant(merchant_id=f"mrc_missing_{uuid4().hex}"))


def test_postgres_repository_does_not_commit_automatically(
    db_session: Session,
):
    repo = PostgresMerchantRepository(db_session)
    merchant = make_merchant()

    repo.add(merchant)

    # Roll back the caller-owned transaction.
    db_session.rollback()

    assert repo.get(merchant.merchant_id) is None
