from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database_models import MerchantDB
from app.models import Merchant, MerchantStatus
from app.repositories.merchant_repository import MerchantRepository
from app.repositories.postgres_merchant_repository import (
    PostgresMerchantRepository,
)
from app.storage import InMemoryStorage


def make_merchant(
    merchant_id: str = "mrc_test_001",
    name: str = "Test Merchant",
    status: MerchantStatus = MerchantStatus.ACTIVE,
) -> Merchant:
    return Merchant(
        merchant_id=merchant_id,
        name=name,
        status=status,
    )


def test_merchant_defaults_and_normalizes_text():
    item = Merchant(
        merchant_id=" mrc_001 ",
        name=" Example Store ",
    )

    assert item.merchant_id == "mrc_001"
    assert item.name == "Example Store"
    assert item.status is MerchantStatus.ACTIVE
    assert item.created_at.tzinfo is not None
    assert item.updated_at.tzinfo is not None


@pytest.mark.parametrize("field", ["merchant_id", "name"])
@pytest.mark.parametrize("value", ["", "   ", None, 123])
def test_merchant_rejects_invalid_text(field, value):
    data = {
        "merchant_id": "mrc_valid",
        "name": "Valid Merchant",
    }
    data[field] = value

    with pytest.raises(ValidationError):
        Merchant(**data)


def test_merchant_rejects_unknown_status():
    with pytest.raises(ValidationError):
        Merchant(
            merchant_id="mrc_1",
            name="Example",
            status="UNKNOWN",
        )


def test_in_memory_repository_crud_and_copy_isolation():
    repo = MerchantRepository(InMemoryStorage())
    item = make_merchant()

    repo.add(item)

    fetched = repo.get(item.merchant_id)

    assert fetched == item
    assert repo.list_all() == [item]

    fetched.name = "External mutation"

    assert repo.get(item.merchant_id).name == item.name

    changed = item.model_copy(
        update={
            "name": "Updated",
            "status": MerchantStatus.SUSPENDED,
            "updated_at": datetime.now(timezone.utc),
        }
    )

    repo.update(changed)

    stored = repo.get(item.merchant_id)

    assert stored is not None
    assert stored.name == "Updated"
    assert stored.status is MerchantStatus.SUSPENDED


def test_in_memory_update_preserves_original_created_at():
    repo = MerchantRepository(InMemoryStorage())

    original_created_at = (
        datetime.now(timezone.utc) - timedelta(days=2)
    )

    item = make_merchant().model_copy(
        update={"created_at": original_created_at}
    )

    repo.add(item)

    attempted_created_at = datetime.now(timezone.utc)

    changed = item.model_copy(
        update={
            "name": "Updated Merchant",
            "status": MerchantStatus.SUSPENDED,
            "created_at": attempted_created_at,
            "updated_at": datetime.now(timezone.utc),
        }
    )

    repo.update(changed)

    stored = repo.get(item.merchant_id)

    assert stored is not None
    assert stored.created_at == original_created_at
    assert stored.created_at != attempted_created_at
    assert stored.name == "Updated Merchant"
    assert stored.status is MerchantStatus.SUSPENDED
    assert stored.updated_at == changed.updated_at


def test_in_memory_duplicate_and_missing_update_rejected():
    repo = MerchantRepository(InMemoryStorage())
    item = make_merchant()

    repo.add(item)

    with pytest.raises(ValueError, match="already exists"):
        repo.add(item)

    with pytest.raises(ValueError, match="does not exist"):
        repo.update(make_merchant("missing"))


def test_reset_clears_merchants():
    backend = InMemoryStorage()
    repo = MerchantRepository(backend)

    repo.add(make_merchant())
    backend.reset()

    assert repo.list_all() == []


def test_sqlalchemy_repository_crud_using_isolated_sqlite_table():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    MerchantDB.__table__.create(engine)

    try:
        with Session(engine) as session:
            repo = PostgresMerchantRepository(session)
            item = make_merchant()

            repo.add(item)
            session.commit()

            fetched = repo.get(item.merchant_id)

            assert fetched is not None
            assert fetched.name == item.name

            assert [
                merchant.merchant_id
                for merchant in repo.list_all()
            ] == [item.merchant_id]

            changed = item.model_copy(
                update={
                    "name": "Updated",
                    "status": MerchantStatus.INACTIVE,
                    "updated_at": datetime.now(timezone.utc),
                }
            )

            repo.update(changed)
            session.commit()

            stored = repo.get(item.merchant_id)

            assert stored is not None
            assert stored.name == "Updated"
            assert stored.status is MerchantStatus.INACTIVE
            assert (
                stored.created_at.replace(tzinfo=timezone.utc)
                == item.created_at
            )

            with pytest.raises(ValueError, match="does not exist"):
                repo.update(make_merchant("missing"))

    finally:
        engine.dispose()


def test_sqlalchemy_repository_duplicate_id_raises_integrity_error():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    MerchantDB.__table__.create(engine)

    try:
        with Session(engine) as session:
            repo = PostgresMerchantRepository(session)
            item = make_merchant()

            repo.add(item)
            session.commit()

            with pytest.raises(IntegrityError):
                repo.add(item)

            session.rollback()

    finally:
        engine.dispose()


def test_sqlalchemy_repository_does_not_commit_automatically():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    MerchantDB.__table__.create(engine)

    try:
        with Session(engine) as session:
            repo = PostgresMerchantRepository(session)

            repo.add(make_merchant())

            assert session.in_transaction()

            session.rollback()

            assert repo.get("mrc_test_001") is None

    finally:
        engine.dispose()
