from copy import deepcopy
from typing import Any, Dict, List, Optional

from app.models import (
    AuditEvent,
    Card,
    Merchant,
    Transaction,
)


class InMemoryStorage:
    """
    In-memory persistence implementation used by the PayGuard AI
    application and test suite.

    The storage layer is responsible only for persistence.

    Business rules such as authorization, capture, settlement,
    refunds, state transitions, and idempotency validation remain
    outside this class.

    The implementation can later be replaced by a database-backed
    repository without changing the service-layer interfaces.
    """

    def __init__(self) -> None:
        self.cards: Dict[str, Card] = {}
        self.merchants: Dict[str, Merchant] = {}
        self.transactions: Dict[str, Transaction] = {}

        # -------------------------------------------------------------------
        # Audit Events
        # -------------------------------------------------------------------

        # Audit events are stored separately from payment transactions.
        # They represent operational/security history and do not contain
        # raw sensitive payment payloads.
        self.audit_events: Dict[str, AuditEvent] = {}

        # -------------------------------------------------------------------
        # Idempotency Records
        # -------------------------------------------------------------------

        # Each record contains:
        #
        #   fingerprint -> deterministic representation of the request
        #   response    -> original API response
        #
        # This allows the API to distinguish:
        #
        #   same key + same request
        #   same key + different request
        #
        self.idempotency_records: Dict[str, Dict[str, Any]] = {}

    # =======================================================================
    # Card Operations
    # =======================================================================

    def add_card(
        self,
        card: Card,
    ) -> None:
        """Persist a new card."""
        self.cards[card.card_id] = card

    def get_card(
        self,
        card_id: str,
    ) -> Optional[Card]:
        """
        Retrieve a card by its unique identifier.

        Returns:
            The stored Card if found, otherwise None.
        """
        return self.cards.get(card_id)

    def update_card(
        self,
        card: Card,
    ) -> None:
        """Persist the current state of an existing card."""
        self.cards[card.card_id] = card

    def card_exists_with_number(
        self,
        card_number: str,
    ) -> bool:
        """Check whether a card with the supplied number already exists."""
        return any(
            existing_card.card_number == card_number
            for existing_card in self.cards.values()
        )

    # =======================================================================
    # Merchant Operations
    # =======================================================================

    def add_merchant(
        self,
        merchant: Merchant,
    ) -> None:
        """Persist a new merchant."""
        if merchant.merchant_id in self.merchants:
            raise ValueError(
                f"Merchant '{merchant.merchant_id}' already exists."
            )

        self.merchants[merchant.merchant_id] = deepcopy(merchant)

    def get_merchant(
        self,
        merchant_id: str,
    ) -> Optional[Merchant]:
        """Retrieve a defensive copy of a merchant."""
        merchant = self.merchants.get(merchant_id)

        if merchant is None:
            return None

        return deepcopy(merchant)

    def list_merchants(self) -> List[Merchant]:
        """Return defensive copies in deterministic order."""
        merchants = sorted(
            self.merchants.values(),
            key=lambda item: (
                item.created_at,
                item.merchant_id,
            ),
        )

        return [
            deepcopy(merchant)
            for merchant in merchants
        ]

    def update_merchant(
        self,
        merchant: Merchant,
    ) -> None:
        """
        Update an existing merchant.

        The original created_at timestamp is preserved.
        The caller-provided updated_at timestamp is retained.
        """
        existing = self.merchants.get(merchant.merchant_id)

        if existing is None:
            raise ValueError(
                f"Merchant '{merchant.merchant_id}' does not exist."
            )

        updated = deepcopy(merchant)
        updated.created_at = existing.created_at

        self.merchants[merchant.merchant_id] = updated

    # =======================================================================
    # Transaction Operations
    # =======================================================================

    def add_transaction(
        self,
        transaction: Transaction,
    ) -> None:
        """Persist a new transaction."""
        self.transactions[transaction.transaction_id] = transaction

    def get_transaction(
        self,
        transaction_id: str,
    ) -> Optional[Transaction]:
        """
        Retrieve a transaction by its unique identifier.

        Returns:
            The stored Transaction if found, otherwise None.
        """
        return self.transactions.get(transaction_id)

    def update_transaction(
        self,
        transaction: Transaction,
    ) -> None:
        """Persist the current state of an existing transaction."""
        self.transactions[transaction.transaction_id] = transaction

    # =======================================================================
    # Audit Operations
    # =======================================================================

    def add_audit_event(
        self,
        event: AuditEvent,
    ) -> None:
        """
        Persist an audit event.

        A deep copy is stored so external references cannot mutate the
        persisted audit record after insertion.
        """
        self.audit_events[event.audit_event_id] = deepcopy(event)

    def get_audit_event(
        self,
        audit_event_id: str,
    ) -> Optional[AuditEvent]:
        """
        Retrieve an audit event by its unique identifier.

        Returns:
            A defensive copy of the AuditEvent if found, otherwise None.
        """
        event = self.audit_events.get(audit_event_id)

        if event is None:
            return None

        return deepcopy(event)

    def list_audit_events(
        self,
    ) -> List[AuditEvent]:
        """
        Return all persisted audit events.

        Defensive copies are returned so callers cannot mutate the
        stored audit records.
        """
        return [
            deepcopy(event)
            for event in self.audit_events.values()
        ]

    # =======================================================================
    # Idempotency Operations
    # =======================================================================

    def get_idempotency_record(
        self,
        idempotency_key: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieve an idempotency record by key.

        A deep copy is returned so callers cannot accidentally mutate
        the persisted idempotency record.
        """
        record = self.idempotency_records.get(idempotency_key)

        if record is None:
            return None

        return deepcopy(record)

    def add_idempotency_record(
        self,
        idempotency_key: str,
        fingerprint: str,
        response: Dict[str, Any],
    ) -> None:
        """
        Persist an idempotency record.

        The request fingerprint and original API response are stored
        together so repeated requests can safely replay the original
        result.
        """
        self.idempotency_records[idempotency_key] = {
            "fingerprint": fingerprint,
            "response": deepcopy(response),
        }

    # =======================================================================
    # Reset
    # =======================================================================

    def reset(self) -> None:
        """
        Clear all persisted application state.

        This method exists for test isolation and local development.

        A production database-backed implementation should not expose
        an equivalent destructive operation through application code.
        """
        self.cards.clear()
        self.merchants.clear()
        self.transactions.clear()
        self.audit_events.clear()
        self.idempotency_records.clear()


# ===========================================================================
# Shared Application Storage
# ===========================================================================

# Single shared in-memory storage instance used by the application.
#
# Repositories depend on this abstraction instead of allowing services
# to manipulate storage directly.
storage = InMemoryStorage()
