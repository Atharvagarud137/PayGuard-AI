from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.database_models import (
    AuditEventDB,
    CardDB,
    IdempotencyRecordDB,
    TransactionDB,
    TransactionEventDB,
)
from app.domain.exceptions import (
    CaptureAmountExceededError,
    InvalidTransactionStateError,
    RefundAmountExceededError,
)
from app.models import (
    Card,
    CardNetwork,
    Transaction,
    TransactionEvent,
    TransactionStatus,
)
from app.repositories.postgres_audit_repository import (
    PostgresAuditRepository,
)
from app.repositories.postgres_card_repository import (
    PostgresCardRepository,
)
from app.repositories.postgres_idempotency_repository import (
    PostgresIdempotencyRepository,
)
from app.repositories.postgres_transaction_repository import (
    PostgresTransactionRepository,
)
from app.services.payment_service import PaymentService
from tests.concurrency import run_concurrently


def test_authorization_rolls_back_all_payment_writes_when_idempotency_fails(
        client,
        issued_card,
        db_session,
        monkeypatch,
):
    """
    A failure after the card, transaction, event, audit, and idempotency
    writes have been flushed must leave none of those writes committed.
    """
    original_add = PostgresIdempotencyRepository.add

    def add_then_fail(self, *args, **kwargs):
        original_add(self, *args, **kwargs)
        raise RuntimeError("injected idempotency persistence failure")

    monkeypatch.setattr(
        PostgresIdempotencyRepository,
        "add",
        add_then_fail,
    )

    correlation_id = str(uuid4())
    with pytest.raises(
            RuntimeError,
            match="injected idempotency persistence failure",
    ):
        client.post(
            "/api/v1/transactions/authorize",
            json={
                "card_id": issued_card["card_id"],
                "amount": "1000.00",
                "merchant_id": "merchant-atomicity-test",
            },
            headers={
                "Idempotency-Key": "atomicity-auth-rollback",
                "X-Correlation-ID": correlation_id,
            },
        )

    db_session.expire_all()

    card = db_session.get(CardDB, issued_card["card_id"])
    assert card is not None
    assert card.balance == Decimal("5000.00")

    assert db_session.scalar(
        select(func.count()).select_from(TransactionDB)
    ) == 0
    assert db_session.scalar(
        select(func.count()).select_from(TransactionEventDB)
    ) == 0
    # Older audit rows from earlier tests are retained by design.
    # Assert that this failed request did not append a new audit record.
    assert db_session.scalar(
        select(func.count())
        .select_from(AuditEventDB)
        .where(AuditEventDB.correlation_id == correlation_id)
    ) == 0
    assert db_session.scalar(
        select(func.count()).select_from(IdempotencyRecordDB)
    ) == 0


def test_capture_rolls_back_transaction_event_and_audit_when_audit_fails(
        client,
        authorized_transaction,
        db_session,
        monkeypatch,
):
    """
    A failure after the capture event and audit row are flushed must restore
    the transaction to AUTHORIZED and retain only its original history.
    """
    original_add = PostgresAuditRepository.add

    def add_then_fail(self, event):
        original_add(self, event)
        if event.action == "CAPTURE":
            raise RuntimeError("injected capture audit persistence failure")

    monkeypatch.setattr(
        PostgresAuditRepository,
        "add",
        add_then_fail,
    )

    transaction_id = authorized_transaction["transaction_id"]

    with pytest.raises(
            RuntimeError,
            match="injected capture audit persistence failure",
    ):
        client.post(
            f"/api/v1/transactions/{transaction_id}/capture",
            json={"capture_amount": "700.00"},
        )

    db_session.expire_all()

    transaction = db_session.get(TransactionDB, transaction_id)
    assert transaction is not None
    assert transaction.status == TransactionStatus.AUTHORIZED.value
    assert transaction.captured_amount == Decimal("0.00")

    event_statuses = db_session.execute(
        select(TransactionEventDB.status)
        .where(TransactionEventDB.transaction_id == transaction_id)
        .order_by(TransactionEventDB.created_at, TransactionEventDB.id)
    ).scalars().all()
    assert event_statuses == [TransactionStatus.AUTHORIZED.value]

    audit_rows = db_session.execute(
        select(AuditEventDB)
        .where(AuditEventDB.transaction_id == transaction_id)
    ).scalars().all()
    audit_actions = [
        (row.metadata_json or {}).get("action")
        for row in audit_rows
    ]
    assert "AUTHORIZE" in audit_actions
    assert "CAPTURE" not in audit_actions


def _session_factory(engine):
    return sessionmaker(
        bind=engine,
        class_=Session,
        autoflush=False,
        expire_on_commit=False,
    )


def _seed_card(factory, card_id: str, balance: Decimal) -> None:
    card_suffix = int(card_id[-8:], 16) % 10_000
    card = Card(
        card_id=card_id,
        cardholder_name="PayGuard Concurrency Test",
        card_number=f"****-****-****-{card_suffix:04d}",
        network=CardNetwork.VISA,
        balance=balance,
        expiry_date="2030-12-31",
    )

    with factory() as db:
        PostgresCardRepository(db).add(card)
        db.commit()


def _cleanup_card(factory, card_id: str) -> None:
    """Remove committed records created by an independent-session test."""
    with factory() as db:
        transaction_ids = select(TransactionDB.id).where(
            TransactionDB.card_id == card_id
        )
        db.execute(
            delete(TransactionEventDB).where(
                TransactionEventDB.transaction_id.in_(transaction_ids)
            )
        )
        db.execute(
            delete(TransactionDB).where(
                TransactionDB.card_id == card_id
            )
        )
        db.execute(
            delete(CardDB).where(CardDB.id == card_id)
        )
        db.commit()


def test_concurrent_authorizations_cannot_overdraw_one_card(test_engine):
    """
    Two independent PostgreSQL sessions authorizing 700 against a 1000
    balance must serialize on the card row: one approves and one declines.
    """
    factory = _session_factory(test_engine)
    card_id = str(uuid4())
    _seed_card(factory, card_id, Decimal("1000.00"))

    def authorize(_):
        with factory() as db:
            service = PaymentService(
                PostgresTransactionRepository(db),
                PostgresCardRepository(db),
            )
            transaction = service.authorize(
                card_id=card_id,
                amount=Decimal("700.00"),
                merchant_id="merchant-concurrency-test",
            )
            db.commit()
            return transaction.status.value

    try:
        statuses = run_concurrently(
            authorize,
            worker_count=2,
            timeout=10,
        )

        assert statuses.count(TransactionStatus.AUTHORIZED.value) == 1
        assert statuses.count(TransactionStatus.DECLINED.value) == 1

        with factory() as db:
            card = db.get(CardDB, card_id)
            assert card is not None
            assert card.balance == Decimal("300.00")

            transaction_statuses = db.execute(
                select(TransactionDB.status)
                .where(TransactionDB.card_id == card_id)
            ).scalars().all()
            assert sorted(transaction_statuses) == [
                TransactionStatus.AUTHORIZED.value,
                TransactionStatus.DECLINED.value,
            ]

            event_statuses = db.execute(
                select(TransactionEventDB.status)
                .where(
                    TransactionEventDB.transaction_id.in_(
                        select(TransactionDB.id).where(
                            TransactionDB.card_id == card_id
                        )
                    )
                )
            ).scalars().all()
            assert sorted(event_statuses) == [
                TransactionStatus.AUTHORIZED.value,
                TransactionStatus.DECLINED.value,
            ]
    finally:
        _cleanup_card(factory, card_id)


def test_concurrent_captures_apply_only_one_lifecycle_transition(test_engine):
    """
    Two independent PostgreSQL sessions capturing the same authorization
    must serialize on the transaction row. Exactly one capture can succeed.
    """
    factory = _session_factory(test_engine)
    card_id = str(uuid4())
    transaction_id = str(uuid4())
    _seed_card(factory, card_id, Decimal("1000.00"))

    transaction = Transaction(
        transaction_id=transaction_id,
        card_id=card_id,
        merchant_id="merchant-concurrency-test",
        authorized_amount=Decimal("1000.00"),
        status=TransactionStatus.AUTHORIZED,
        history=[
            TransactionEvent(
                status=TransactionStatus.AUTHORIZED,
                detail="Payment authorized",
            )
        ],
    )

    with factory() as db:
        PostgresTransactionRepository(db).add(transaction)
        db.commit()


    def capture(worker_index):
        capture_amount = (
            Decimal("600.00"),
            Decimal("700.00"),
        )[worker_index]
        with factory() as db:
            service = PaymentService(
                PostgresTransactionRepository(db),
                PostgresCardRepository(db),
            )
            try:
                service.capture(
                    transaction_id=transaction_id,
                    capture_amount=capture_amount,
                )
                db.commit()
                return "CAPTURED"
            except (InvalidTransactionStateError, CaptureAmountExceededError):
                db.rollback()
                return "REJECTED"

    try:
        outcomes = run_concurrently(
            capture,
            worker_count=2,
            timeout=10,
        )

        assert outcomes.count("CAPTURED") == 1
        assert outcomes.count("REJECTED") == 1

        with factory() as db:
            persisted = db.get(TransactionDB, transaction_id)
            assert persisted is not None
            assert persisted.status == TransactionStatus.CAPTURED.value
            assert persisted.captured_amount in {
                Decimal("600.00"),
                Decimal("700.00"),
            }
            assert persisted.captured_amount <= persisted.authorized_amount

            event_statuses = db.execute(
                select(TransactionEventDB.status)
                .where(
                    TransactionEventDB.transaction_id == transaction_id
                )
            ).scalars().all()
            assert sorted(event_statuses) == [
                TransactionStatus.AUTHORIZED.value,
                TransactionStatus.CAPTURED.value,
            ]
    finally:
        _cleanup_card(factory, card_id)



def test_concurrent_refunds_cannot_exceed_settled_amount(test_engine):
    """
    Two independent PostgreSQL sessions refunding 700 against a settled
    amount of 1000 must serialize on the transaction row. Only one refund
    can be accepted.
    """
    factory = _session_factory(test_engine)
    card_id = str(uuid4())
    transaction_id = str(uuid4())
    _seed_card(factory, card_id, Decimal("1000.00"))

    transaction = Transaction(
        transaction_id=transaction_id,
        card_id=card_id,
        merchant_id="merchant-concurrency-test",
        authorized_amount=Decimal("1000.00"),
        captured_amount=Decimal("1000.00"),
        settled_amount=Decimal("1000.00"),
        status=TransactionStatus.SETTLED,
        history=[
            TransactionEvent(
                status=TransactionStatus.AUTHORIZED,
                detail="Payment authorized",
            ),
            TransactionEvent(
                status=TransactionStatus.CAPTURED,
                detail="Amount captured",
            ),
            TransactionEvent(
                status=TransactionStatus.SETTLED,
                detail="Transaction settled",
            ),
        ],
    )

    with factory() as db:
        PostgresTransactionRepository(db).add(transaction)
        db.commit()


    def refund(worker_index):
        refund_amount = (
            Decimal("600.00"),
            Decimal("700.00"),
        )[worker_index]
        with factory() as db:
            service = PaymentService(
                PostgresTransactionRepository(db),
                PostgresCardRepository(db),
            )
            try:
                updated, _remaining = service.refund(
                    transaction_id=transaction_id,
                    refund_amount=refund_amount,
                )
                db.commit()
                return updated.status.value
            except RefundAmountExceededError:
                db.rollback()
                return "REJECTED"

    try:
        outcomes = run_concurrently(
            refund,
            worker_count=2,
            timeout=10,
        )

        assert outcomes.count(
            TransactionStatus.PARTIALLY_REFUNDED.value
        ) == 1
        assert outcomes.count("REJECTED") == 1

        with factory() as db:
            persisted = db.get(TransactionDB, transaction_id)
            assert persisted is not None
            assert (
                persisted.status
                == TransactionStatus.PARTIALLY_REFUNDED.value
            )
            assert persisted.refunded_amount in {
                Decimal("600.00"),
                Decimal("700.00"),
            }
            assert persisted.refunded_amount <= persisted.settled_amount
            assert (
                persisted.settled_amount - persisted.refunded_amount
                >= Decimal("0.00")
            )

            event_statuses = db.execute(
                select(TransactionEventDB.status)
                .where(
                    TransactionEventDB.transaction_id == transaction_id
                )
            ).scalars().all()
            assert sorted(event_statuses) == [
                TransactionStatus.AUTHORIZED.value,
                TransactionStatus.CAPTURED.value,
                TransactionStatus.PARTIALLY_REFUNDED.value,
                TransactionStatus.SETTLED.value,
            ]
    finally:
        _cleanup_card(factory, card_id)


def test_concurrent_partial_captures_that_fit_authorization_both_commit(
        test_engine,
):
    """Two partial captures may both commit when their sum fits the authorization."""
    factory = _session_factory(test_engine)
    card_id = str(uuid4())
    transaction_id = str(uuid4())
    _seed_card(factory, card_id, Decimal("1000.00"))
    transaction = Transaction(
        transaction_id=transaction_id,
        card_id=card_id,
        merchant_id="merchant-concurrency-test",
        authorized_amount=Decimal("1000.00"),
        status=TransactionStatus.AUTHORIZED,
        history=[
            TransactionEvent(
                status=TransactionStatus.AUTHORIZED,
                detail="Payment authorized",
            )
        ],
    )
    with factory() as db:
        PostgresTransactionRepository(db).add(transaction)
        db.commit()

    def capture(_worker_index):
        with factory() as db:
            service = PaymentService(
                PostgresTransactionRepository(db),
                PostgresCardRepository(db),
            )
            service.capture(
                transaction_id=transaction_id,
                capture_amount=Decimal("400.00"),
            )
            db.commit()
            return "CAPTURED"

    try:
        outcomes = run_concurrently(capture, worker_count=2, timeout=10)
        assert outcomes == ["CAPTURED", "CAPTURED"]
        with factory() as db:
            persisted = db.get(TransactionDB, transaction_id)
            assert persisted is not None
            assert persisted.captured_amount == Decimal("800.00")
            assert persisted.captured_amount <= persisted.authorized_amount
            captured_events = db.scalar(
                select(func.count())
                .select_from(TransactionEventDB)
                .where(
                    TransactionEventDB.transaction_id == transaction_id,
                    TransactionEventDB.status == TransactionStatus.CAPTURED.value,
                )
            )
            assert captured_events == 2
    finally:
        _cleanup_card(factory, card_id)


def test_capture_and_settlement_race_preserves_valid_lifecycle_order(
        test_engine,
):
    """Settlement either observes no capture or follows the committed capture."""
    factory = _session_factory(test_engine)
    card_id = str(uuid4())
    transaction_id = str(uuid4())
    _seed_card(factory, card_id, Decimal("1000.00"))
    transaction = Transaction(
        transaction_id=transaction_id,
        card_id=card_id,
        merchant_id="merchant-concurrency-test",
        authorized_amount=Decimal("1000.00"),
        status=TransactionStatus.AUTHORIZED,
        history=[
            TransactionEvent(
                status=TransactionStatus.AUTHORIZED,
                detail="Payment authorized",
            )
        ],
    )
    with factory() as db:
        PostgresTransactionRepository(db).add(transaction)
        db.commit()

    def capture(_worker_index):
        with factory() as db:
            service = PaymentService(
                PostgresTransactionRepository(db),
                PostgresCardRepository(db),
            )
            service.capture(transaction_id, Decimal("600.00"))
            db.commit()
            return "CAPTURED"

    def settle(_worker_index):
        with factory() as db:
            service = PaymentService(
                PostgresTransactionRepository(db),
                PostgresCardRepository(db),
            )
            try:
                service.settle(transaction_id)
                db.commit()
                return "SETTLED"
            except InvalidTransactionStateError:
                db.rollback()
                return "REJECTED"

    try:
        outcomes = run_concurrently(
            lambda index: capture(index) if index == 0 else settle(index),
            worker_count=2,
            timeout=10,
        )
        assert outcomes[0] == "CAPTURED"
        assert outcomes[1] in {"SETTLED", "REJECTED"}
        with factory() as db:
            persisted = db.get(TransactionDB, transaction_id)
            assert persisted is not None
            assert persisted.status in {
                TransactionStatus.CAPTURED.value,
                TransactionStatus.SETTLED.value,
            }
            assert persisted.captured_amount == Decimal("600.00")
            if persisted.status == TransactionStatus.SETTLED.value:
                assert persisted.settled_amount == Decimal("600.00")
            else:
                assert persisted.settled_amount == Decimal("0.00")
            statuses = db.execute(
                select(TransactionEventDB.status)
                .where(TransactionEventDB.transaction_id == transaction_id)
            ).scalars().all()
            assert statuses.count(TransactionStatus.AUTHORIZED.value) == 1
            assert statuses.count(TransactionStatus.CAPTURED.value) == 1
            assert statuses.count(TransactionStatus.SETTLED.value) == (
                1 if persisted.status == TransactionStatus.SETTLED.value else 0
            )
    finally:
        _cleanup_card(factory, card_id)


def test_settlement_and_refund_race_preserves_valid_lifecycle_order(
        test_engine,
):
    """Refund either rejects before settlement or follows the committed settlement."""
    factory = _session_factory(test_engine)
    card_id = str(uuid4())
    transaction_id = str(uuid4())
    _seed_card(factory, card_id, Decimal("1000.00"))
    transaction = Transaction(
        transaction_id=transaction_id,
        card_id=card_id,
        merchant_id="merchant-concurrency-test",
        authorized_amount=Decimal("1000.00"),
        captured_amount=Decimal("1000.00"),
        status=TransactionStatus.CAPTURED,
        history=[
            TransactionEvent(
                status=TransactionStatus.AUTHORIZED,
                detail="Payment authorized",
            ),
            TransactionEvent(
                status=TransactionStatus.CAPTURED,
                detail="Amount captured",
            ),
        ],
    )
    with factory() as db:
        PostgresTransactionRepository(db).add(transaction)
        db.commit()

    def settle(_worker_index):
        with factory() as db:
            service = PaymentService(
                PostgresTransactionRepository(db),
                PostgresCardRepository(db),
            )
            service.settle(transaction_id)
            db.commit()
            return "SETTLED"

    def refund(_worker_index):
        with factory() as db:
            service = PaymentService(
                PostgresTransactionRepository(db),
                PostgresCardRepository(db),
            )
            try:
                updated, _remaining = service.refund(
                    transaction_id=transaction_id,
                    refund_amount=Decimal("250.00"),
                )
                db.commit()
                return updated.status.value
            except InvalidTransactionStateError:
                db.rollback()
                return "REJECTED"

    try:
        outcomes = run_concurrently(
            lambda index: settle(index) if index == 0 else refund(index),
            worker_count=2,
            timeout=10,
        )
        assert outcomes[0] == "SETTLED"
        assert outcomes[1] in {
            "REJECTED",
            TransactionStatus.PARTIALLY_REFUNDED.value,
        }
        with factory() as db:
            persisted = db.get(TransactionDB, transaction_id)
            assert persisted is not None
            assert persisted.status in {
                TransactionStatus.SETTLED.value,
                TransactionStatus.PARTIALLY_REFUNDED.value,
            }
            assert persisted.settled_amount == Decimal("1000.00")
            expected_refund = (
                Decimal("250.00")
                if persisted.status == TransactionStatus.PARTIALLY_REFUNDED.value
                else Decimal("0.00")
            )
            assert persisted.refunded_amount == expected_refund
            statuses = db.execute(
                select(TransactionEventDB.status)
                .where(TransactionEventDB.transaction_id == transaction_id)
            ).scalars().all()
            assert statuses.count(TransactionStatus.SETTLED.value) == 1
            assert statuses.count(
                TransactionStatus.PARTIALLY_REFUNDED.value
            ) == (1 if expected_refund else 0)
    finally:
        _cleanup_card(factory, card_id)
