from typing import Optional

from app.models import Merchant
from app.repositories.interfaces import MerchantRepositoryProtocol
from app.storage import InMemoryStorage, storage


class MerchantRepository(MerchantRepositoryProtocol):
    """In-memory merchant repository."""

    def __init__(
        self,
        storage_backend: Optional[InMemoryStorage] = None,
    ) -> None:
        self.storage = (
            storage_backend
            if storage_backend is not None
            else storage
        )

    def add(self, merchant: Merchant) -> None:
        self.storage.add_merchant(merchant)

    def get(self, merchant_id: str) -> Optional[Merchant]:
        return self.storage.get_merchant(merchant_id)

    def list_all(self) -> list[Merchant]:
        return self.storage.list_merchants()

    def update(self, merchant: Merchant) -> None:
        self.storage.update_merchant(merchant)