
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database_models import MerchantDB
from app.models import Merchant, MerchantStatus
from app.repositories.interfaces import MerchantRepositoryProtocol


class PostgresMerchantRepository(MerchantRepositoryProtocol):
    """PostgreSQL-backed merchant repository.

    The caller owns transaction boundaries. This repository never commits
    or rolls back the supplied session.
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, merchant: Merchant) -> None:
        """Add a merchant and flush without committing."""
        self.db.add(self._to_db_model(merchant))
        self.db.flush()

    def get(self, merchant_id: str) -> Optional[Merchant]:
        """Retrieve a merchant by ID."""
        statement = select(MerchantDB).where(
            MerchantDB.merchant_id == merchant_id
        )

        record = self.db.execute(statement).scalar_one_or_none()

        if record is None:
            return None

        return self._to_domain_model(record)

    def list_all(self) -> list[Merchant]:
        """Return merchants in deterministic order."""
        statement = select(MerchantDB).order_by(
            MerchantDB.created_at,
            MerchantDB.merchant_id,
        )

        records = self.db.execute(statement).scalars().all()

        return [
            self._to_domain_model(record)
            for record in records
        ]

    def update(self, merchant: Merchant) -> None:
        """Update an existing merchant without changing created_at."""
        statement = select(MerchantDB).where(
            MerchantDB.merchant_id == merchant.merchant_id
        )

        record = self.db.execute(statement).scalar_one_or_none()

        if record is None:
            raise ValueError(
                f"Merchant '{merchant.merchant_id}' does not exist."
            )

        record.name = merchant.name
        record.status = merchant.status.value
        record.updated_at = merchant.updated_at

        self.db.flush()

    @staticmethod
    def _to_db_model(merchant: Merchant) -> MerchantDB:
        """Convert a domain merchant into a SQLAlchemy model."""
        return MerchantDB(
            merchant_id=merchant.merchant_id,
            name=merchant.name,
            status=merchant.status.value,
            created_at=merchant.created_at,
            updated_at=merchant.updated_at,
        )

    @staticmethod
    def _to_domain_model(record: MerchantDB) -> Merchant:
        """Convert a SQLAlchemy model into a domain merchant."""
        return Merchant(
            merchant_id=record.merchant_id,
            name=record.name,
            status=MerchantStatus(record.status),
            created_at=record.created_at,
            updated_at=record.updated_at,
        )
