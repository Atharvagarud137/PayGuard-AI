from decimal import Decimal
from threading import Event, Lock
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.database_models import (
    AuditEventDB,
    CardDB,
    IdempotencyRecordDB,
    TransactionDB,
    TransactionEventDB,
)
from app.main import (
    authorize_transaction,
    capture_transaction,
    refund_transaction,
    settle_transaction,
)
from app.models import (
    AuthorizeRequest,
    CaptureRequest,
    Card,
    CardNetwork,
    RefundRequest,
)
from app.repositories.postgres_card_repository import (
    PostgresCardRepository,
)
from app.repositories.postgres_transaction_repository import (
    PostgresTransactionRepository,
)
from app.services.payment_service import PaymentService
from app.repositories.postgres_idempotency_repository import (
    PostgresIdempotencyRepository,
)
from tests.concurrency import run_concurrently


def _seed_payment_state(engine, stage: str) -> tuple[str, str | None]:
    card_id = str(uuid4())
    suffix = int(card_id[-8:], 16) % 10_000

    with Session(engine, autoflush=False, expire_on_commit=False) as db:
        PostgresCardRepository(db).add(
            Card(
                card_id=card_id,
                cardholder_name="PayGuard Idempotency Test",
                card_number=f"****-****-****-{suffix:04d}",
                network=CardNetwork.VISA,
                balance=Decimal("5000.00"),
                expiry_date="12/2030",
            )
        )

        transaction_id = None
        if stage != "authorization":
            service = PaymentService(
                PostgresTransactionRepository(db),
                PostgresCardRepository(db),
            )
            transaction = service.authorize(
                card_id=card_id,
                amount=Decimal("1000.00"),
                merchant_id="merchant-idempotency-test",
            )
            transaction_id = transaction.transaction_id

            if stage in ("settlement", "refund"):
                service.capture(
                    transaction_id,
                    Decimal("1000.00"),
                )

            if stage == "refund":
                service.settle(transaction_id)

        db.commit()

    return card_id, transaction_id


def _run_concurrent_duplicate_requests(
        engine,
        monkeypatch,
        *,
        service_method: str,
        request_factory,
):
    first_operation_entered = Event()
    second_claim_attempting = Event()
    release_first_operation = Event()
    claim_counter_lock = Lock()
    claim_count = 0

    original_method = getattr(PaymentService, service_method)
    original_claim = PostgresIdempotencyRepository.claim

    def pause_first_operation(self, *args, **kwargs):
        first_operation_entered.set()
        if not release_first_operation.wait(timeout=15):
            raise TimeoutError("Timed out waiting to release first request")
        return original_method(self, *args, **kwargs)

    def observe_claim(self, key):
        nonlocal claim_count
        with claim_counter_lock:
            claim_count += 1
            current_claim = claim_count
        if current_claim == 2:
            second_claim_attempting.set()
        return original_claim(self, key)

    monkeypatch.setattr(PaymentService, service_method, pause_first_operation)
    monkeypatch.setattr(PostgresIdempotencyRepository, "claim", observe_claim)

    def send_request(_worker_index):
        with Session(
                engine,
                autoflush=False,
                expire_on_commit=False,
        ) as db:
            return request_factory(db)

    def release_after_overlap_is_established():
        try:
            assert first_operation_entered.wait(timeout=10), (
                "The first request did not reach the payment operation."
            )
            assert second_claim_attempting.wait(timeout=10), (
                "The second request did not attempt the same idempotency key "
                "while the first operation was paused."
            )
        finally:
            release_first_operation.set()

    return run_concurrently(
        send_request,
        worker_count=2,
        timeout=20,
        after_start=release_after_overlap_is_established,
    )

def _cleanup_payment_state(engine, card_id: str, key: str) -> None:
    with Session(engine) as db:
        transaction_ids = select(TransactionDB.id).where(
            TransactionDB.card_id == card_id
        )
        db.execute(
            delete(TransactionEventDB).where(
                TransactionEventDB.transaction_id.in_(transaction_ids)
            )
        )
        db.execute(
            delete(IdempotencyRecordDB).where(
                IdempotencyRecordDB.idempotency_key == key
            )
        )
        db.execute(
            delete(TransactionDB).where(
                TransactionDB.card_id == card_id
            )
        )
        db.execute(delete(CardDB).where(CardDB.id == card_id))
        db.commit()


def _assert_one_replay_record_and_audit(
        engine,
        transaction_id: str,
        idempotency_key: str,
) -> None:
    with Session(engine) as db:
        replay_count = db.scalar(
            select(func.count())
            .select_from(IdempotencyRecordDB)
            .where(
                IdempotencyRecordDB.idempotency_key == idempotency_key
            )
        )
        audit_count = db.scalar(
            select(func.count())
            .select_from(AuditEventDB)
            .where(AuditEventDB.transaction_id == transaction_id)
        )

    assert replay_count == 1
    assert audit_count == 1


def test_concurrent_duplicate_authorizations_execute_once(
        test_engine,
        monkeypatch,
):
    card_id, _ = _seed_payment_state(test_engine, "authorization")
    key = f"concurrent-auth-{uuid4()}"

    try:
        def request_factory(db):
            return authorize_transaction(
                request=AuthorizeRequest(
                    card_id=card_id,
                    amount=Decimal("1000.00"),
                    merchant_id="merchant-idempotency-test",
                ),
                x_simulate_failure=None,
                idempotency_key=key,
                correlation_id=None,
                db=db,
            )

        first, second = _run_concurrent_duplicate_requests(
            test_engine,
            monkeypatch,
            service_method="authorize",
            request_factory=request_factory,
        )

        assert first["transaction_id"] == second["transaction_id"]
        first_status = getattr(first["status"], "value", first["status"])
        assert first_status == second["status"]
        assert Decimal(str(first["authorized_amount"])) == Decimal(
            str(second["authorized_amount"])
        )
        transaction_id = first["transaction_id"]

        with Session(test_engine) as db:
            card = db.get(CardDB, card_id)
            transaction_count = db.scalar(
                select(func.count())
                .select_from(TransactionDB)
                .where(TransactionDB.card_id == card_id)
            )

        assert card is not None
        assert card.balance == Decimal("4000.00")
        assert transaction_count == 1
        _assert_one_replay_record_and_audit(
            test_engine,
            transaction_id,
            key,
        )
    finally:
        _cleanup_payment_state(test_engine, card_id, key)


def test_concurrent_duplicate_captures_execute_once(
        test_engine,
        monkeypatch,
):
    card_id, transaction_id = _seed_payment_state(test_engine, "capture")
    key = f"concurrent-capture-{uuid4()}"

    try:
        def request_factory(db):
            return capture_transaction(
                transaction_id=transaction_id,
                request=CaptureRequest(
                    capture_amount=Decimal("700.00"),
                ),
                x_simulate_failure=None,
                idempotency_key=key,
                correlation_id=None,
                db=db,
            )

        first, second = _run_concurrent_duplicate_requests(
            test_engine,
            monkeypatch,
            service_method="capture",
            request_factory=request_factory,
        )

        assert first["transaction_id"] == second["transaction_id"]
        first_status = getattr(first["status"], "value", first["status"])
        assert first_status == second["status"]
        assert Decimal(str(first["captured_amount"])) == Decimal(
            str(second["captured_amount"])
        )

        with Session(test_engine) as db:
            transaction = db.get(TransactionDB, transaction_id)
            captured_events = db.scalar(
                select(func.count())
                .select_from(TransactionEventDB)
                .where(
                    TransactionEventDB.transaction_id == transaction_id,
                    TransactionEventDB.status == "CAPTURED",
                )
            )

        assert transaction is not None
        assert transaction.status == "CAPTURED"
        assert transaction.captured_amount == Decimal("700.00")
        assert captured_events == 1
        _assert_one_replay_record_and_audit(
            test_engine,
            transaction_id,
            key,
        )
    finally:
        _cleanup_payment_state(test_engine, card_id, key)


def test_concurrent_duplicate_settlements_execute_once(
        test_engine,
        monkeypatch,
):
    card_id, transaction_id = _seed_payment_state(test_engine, "settlement")
    key = f"concurrent-settlement-{uuid4()}"

    try:
        def request_factory(db):
            return settle_transaction(
                transaction_id=transaction_id,
                x_simulate_failure=None,
                idempotency_key=key,
                correlation_id=None,
                db=db,
            )

        first, second = _run_concurrent_duplicate_requests(
            test_engine,
            monkeypatch,
            service_method="settle",
            request_factory=request_factory,
        )

        assert first["transaction_id"] == second["transaction_id"]
        first_status = getattr(first["status"], "value", first["status"])
        assert first_status == second["status"]
        first_settled_at = first["settled_at"]
        second_settled_at = second["settled_at"]
        if hasattr(first_settled_at, "isoformat"):
            first_settled_at = first_settled_at.isoformat().replace("+00:00", "Z")
        if hasattr(second_settled_at, "isoformat"):
            second_settled_at = second_settled_at.isoformat().replace("+00:00", "Z")
        assert first_settled_at == second_settled_at

        with Session(test_engine) as db:
            transaction = db.get(TransactionDB, transaction_id)
            settled_events = db.scalar(
                select(func.count())
                .select_from(TransactionEventDB)
                .where(
                    TransactionEventDB.transaction_id == transaction_id,
                    TransactionEventDB.status == "SETTLED",
                )
            )

        assert transaction is not None
        assert transaction.status == "SETTLED"
        assert transaction.settled_amount == Decimal("1000.00")
        assert settled_events == 1
        _assert_one_replay_record_and_audit(
            test_engine,
            transaction_id,
            key,
        )
    finally:
        _cleanup_payment_state(test_engine, card_id, key)


def test_concurrent_duplicate_refunds_execute_once(
        test_engine,
        monkeypatch,
):
    card_id, transaction_id = _seed_payment_state(test_engine, "refund")
    key = f"concurrent-refund-{uuid4()}"

    try:
        def request_factory(db):
            return refund_transaction(
                transaction_id=transaction_id,
                request=RefundRequest(
                    refund_amount=Decimal("400.00"),
                ),
                x_simulate_failure=None,
                idempotency_key=key,
                correlation_id=None,
                db=db,
            )

        first, second = _run_concurrent_duplicate_requests(
            test_engine,
            monkeypatch,
            service_method="refund",
            request_factory=request_factory,
        )

        assert first["transaction_id"] == second["transaction_id"]
        assert first["refund_id"] == second["refund_id"]
        first_status = getattr(first["status"], "value", first["status"])
        assert first_status == second["status"]
        assert Decimal(str(first["remaining_balance"])) == Decimal(
            str(second["remaining_balance"])
        )

        with Session(test_engine) as db:
            transaction = db.get(TransactionDB, transaction_id)
            refund_events = db.scalar(
                select(func.count())
                .select_from(TransactionEventDB)
                .where(
                    TransactionEventDB.transaction_id == transaction_id,
                    TransactionEventDB.status == "PARTIALLY_REFUNDED",
                )
            )

        assert transaction is not None
        assert transaction.status == "PARTIALLY_REFUNDED"
        assert transaction.refunded_amount == Decimal("400.00")
        assert refund_events == 1
        _assert_one_replay_record_and_audit(
            test_engine,
            transaction_id,
            key,
        )
    finally:
        _cleanup_payment_state(test_engine, card_id, key)


def test_concurrent_conflicting_refunds_allow_only_one_request(
        test_engine,
        monkeypatch,
):
    card_id, transaction_id = _seed_payment_state(test_engine, "refund")
    key = f"concurrent-conflicting-refund-{uuid4()}"
    first_operation_entered = Event()
    second_claim_attempting = Event()
    release_first_operation = Event()
    claim_counter_lock = Lock()
    claim_count = 0

    original_refund = PaymentService.refund
    original_claim = PostgresIdempotencyRepository.claim

    def pause_first_refund(self, *args, **kwargs):
        first_operation_entered.set()
        if not release_first_operation.wait(timeout=15):
            raise TimeoutError("Timed out waiting to release first refund")
        return original_refund(self, *args, **kwargs)

    def observe_claim(self, idempotency_key):
        nonlocal claim_count
        with claim_counter_lock:
            claim_count += 1
            if claim_count == 2:
                second_claim_attempting.set()
        return original_claim(self, idempotency_key)

    monkeypatch.setattr(PaymentService, "refund", pause_first_refund)
    monkeypatch.setattr(
        PostgresIdempotencyRepository, "claim", observe_claim
    )

    def send_request(worker_index):
        amount = Decimal("100.00") if worker_index == 0 else Decimal("200.00")
        with Session(
                test_engine,
                autoflush=False,
                expire_on_commit=False,
        ) as db:
            try:
                response = refund_transaction(
                    transaction_id=transaction_id,
                    request=RefundRequest(refund_amount=amount),
                    x_simulate_failure=None,
                    idempotency_key=key,
                    correlation_id=None,
                    db=db,
                )
                return {"status_code": 200, "amount": amount, "body": response}
            except HTTPException as exc:
                return {"status_code": exc.status_code, "detail": exc.detail}

    def release_after_conflict_is_contending():
        try:
            assert first_operation_entered.wait(timeout=10), (
                "The first refund did not reach the payment operation."
            )
            assert second_claim_attempting.wait(timeout=10), (
                "The conflicting request did not contend for the same key."
            )
        finally:
            release_first_operation.set()

    try:
        first, second = run_concurrently(
            send_request,
            worker_count=2,
            timeout=20,
            after_start=release_after_conflict_is_contending,
        )
        outcomes = [first, second]
        successful = [item for item in outcomes if item["status_code"] == 200]
        conflicts = [item for item in outcomes if item["status_code"] == 409]

        assert len(successful) == 1
        assert len(conflicts) == 1
        assert conflicts[0]["detail"] == (
            "Idempotency-Key has already been used for a different request"
        )

        with Session(test_engine) as db:
            transaction = db.get(TransactionDB, transaction_id)
            refund_events = db.scalar(
                select(func.count())
                .select_from(TransactionEventDB)
                .where(
                    TransactionEventDB.transaction_id == transaction_id,
                    TransactionEventDB.status == "PARTIALLY_REFUNDED",
                )
            )

        assert transaction is not None
        assert transaction.status == "PARTIALLY_REFUNDED"
        assert transaction.refunded_amount == successful[0]["amount"]
        assert refund_events == 1
        _assert_one_replay_record_and_audit(test_engine, transaction_id, key)
    finally:
        release_first_operation.set()
        _cleanup_payment_state(test_engine, card_id, key)
