from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app

from app.database_models import (
    AuditEventDB,
    CardDB,
    IdempotencyRecordDB,
    TransactionDB,
    TransactionEventDB,
)


def test_timeout_before_authorization_processing_has_no_mutation(
        client,
        issued_card,
        db_session,
):
    """The legacy TIMEOUT is rejected before authorization state is touched."""
    key = "day15-before-processing-timeout"
    response = client.post(
        "/api/v1/transactions/authorize",
        json={
            "card_id": issued_card["card_id"],
            "amount": "1000.00",
            "merchant_id": "merchant-day15-before",
        },
        headers={
            "Idempotency-Key": key,
            "X-Simulate-Failure": "TIMEOUT",
        },
    )

    assert response.status_code == 504
    assert response.json()["detail"] == "Simulated timeout occurred"

    db_session.expire_all()
    card = db_session.get(CardDB, issued_card["card_id"])
    transactions = db_session.execute(
        select(TransactionDB).where(
            TransactionDB.card_id == issued_card["card_id"]
        )
    ).scalars().all()
    idempotency_records = db_session.execute(
        select(IdempotencyRecordDB).where(
            IdempotencyRecordDB.idempotency_key == key
        )
    ).scalars().all()

    assert card is not None
    assert card.balance == issued_card["balance"]
    assert transactions == []
    assert idempotency_records == []


def test_post_commit_timeout_retry_recovers_committed_authorization(
        client,
        issued_card,
        db_session,
):
    """A post-commit 504 is ambiguous to the caller but recoverable by key."""
    key = "day15-after-commit-response-loss"
    payload = {
        "card_id": issued_card["card_id"],
        "amount": "1000.00",
        "merchant_id": "merchant-day15-after",
    }
    first = client.post(
        "/api/v1/transactions/authorize",
        json=payload,
        headers={
            "Idempotency-Key": key,
            "X-Simulate-Failure": "POST_COMMIT_RESPONSE_LOSS",
        },
    )
    assert first.status_code == 504

    retry = client.post(
        "/api/v1/transactions/authorize",
        json=payload,
        headers={"Idempotency-Key": key},
    )
    assert retry.status_code == 200
    assert retry.json()["status"] == "AUTHORIZED"

    db_session.expire_all()
    transactions = db_session.execute(
        select(TransactionDB).where(
            TransactionDB.card_id == issued_card["card_id"]
        )
    ).scalars().all()
    card = db_session.get(CardDB, issued_card["card_id"])
    idempotency_records = db_session.execute(
        select(IdempotencyRecordDB).where(
            IdempotencyRecordDB.idempotency_key == key
        )
    ).scalars().all()

    assert len(transactions) == 1
    assert card is not None
    assert card.balance == issued_card["balance"] - 1000
    assert len(idempotency_records) == 1
    audit_events = db_session.execute(
        select(AuditEventDB).where(
            AuditEventDB.transaction_id == transactions[0].id
        )
    ).scalars().all()
    assert len(audit_events) == 1
    assert retry.json()["transaction_id"] == transactions[0].id


def test_unsupported_during_processing_timeout_is_rejected_without_mutation(
        client,
        issued_card,
        db_session,
):
    """No mid-transaction timeout is claimed until a deterministic seam exists."""
    response = client.post(
        "/api/v1/transactions/authorize",
        json={
            "card_id": issued_card["card_id"],
            "amount": "1000.00",
            "merchant_id": "merchant-day15-during",
        },
        headers={
            "Idempotency-Key": "day15-unsupported-mid-processing",
            "X-Simulate-Failure": "DURING_PROCESSING_TIMEOUT",
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"] == (
        "Unsupported failure simulation value"
    )

    db_session.expire_all()
    card = db_session.get(CardDB, issued_card["card_id"])
    transactions = db_session.execute(
        select(TransactionDB).where(
            TransactionDB.card_id == issued_card["card_id"]
        )
    ).scalars().all()
    assert card is not None
    assert card.balance == issued_card["balance"]
    assert transactions == []



def test_committed_authorization_recovers_after_interrupted_response(
        test_engine,
):
    """A fresh request recovers a durable commit after the response path aborts."""
    class InterruptAfterCommitSession(Session):
        interrupted = False

        def commit(self):
            super().commit()
            if not self.interrupted:
                self.interrupted = True
                raise RuntimeError("controlled post-commit interruption")

    normal_factory = sessionmaker(
        bind=test_engine,
        class_=Session,
        expire_on_commit=False,
    )
    interrupted_factory = sessionmaker(
        bind=test_engine,
        class_=InterruptAfterCommitSession,
        expire_on_commit=False,
    )

    def install_factory(factory):
        def override_get_db():
            session = factory()
            try:
                yield session
            finally:
                session.close()
        app.dependency_overrides[get_db] = override_get_db

    key = "day16-process-interruption-recovery"
    payload = {
        "card_id": None,
        "amount": "1000.00",
        "merchant_id": "merchant-day16-recovery",
    }

    try:
        install_factory(normal_factory)
        with TestClient(app, raise_server_exceptions=False) as client:
            card_response = client.post(
                "/api/v1/cards",
                json={
                    "cardholder_name": "PayGuard Day 16 Synthetic",
                    "network": "VISA",
                    "initial_balance": "5000.00",
                    "expiry_date": "2030-12-31",
                },
            )
            assert card_response.status_code == 201
            payload["card_id"] = card_response.json()["card_id"]

            install_factory(interrupted_factory)
            interrupted = client.post(
                "/api/v1/transactions/authorize",
                json=payload,
                headers={"Idempotency-Key": key},
            )
            assert interrupted.status_code == 500
            assert interrupted.json()["detail"] == "Internal server error"

            install_factory(normal_factory)
            recovered = client.post(
                "/api/v1/transactions/authorize",
                json=payload,
                headers={"Idempotency-Key": key},
            )
            assert recovered.status_code == 200
            assert recovered.json()["status"] == "AUTHORIZED"

        with normal_factory() as verification:
            card = verification.get(CardDB, payload["card_id"])
            transactions = verification.execute(
                select(TransactionDB).where(
                    TransactionDB.card_id == payload["card_id"]
                )
            ).scalars().all()
            records = verification.execute(
                select(IdempotencyRecordDB).where(
                    IdempotencyRecordDB.idempotency_key == key
                )
            ).scalars().all()

            assert card is not None
            assert card.balance == 4000
            assert len(transactions) == 1
            assert len(records) == 1
            audit_events = verification.execute(
                select(AuditEventDB).where(
                    AuditEventDB.transaction_id == transactions[0].id
                )
            ).scalars().all()
            assert len(audit_events) == 1
            assert recovered.json()["transaction_id"] == transactions[0].id
    finally:
        app.dependency_overrides.pop(get_db, None)

        # Keep this independent-session recovery test from polluting later
        # aggregate tests. Audit rows are append-only historical evidence and
        # intentionally survive cleanup of the synthetic payment records.
        if payload["card_id"] is not None:
            with normal_factory() as cleanup:
                transaction_ids = select(TransactionDB.id).where(
                    TransactionDB.card_id == payload["card_id"]
                )
                cleanup.execute(
                    delete(TransactionEventDB).where(
                        TransactionEventDB.transaction_id.in_(transaction_ids)
                    )
                )
                cleanup.execute(
                    delete(IdempotencyRecordDB).where(
                        IdempotencyRecordDB.idempotency_key == key
                    )
                )
                cleanup.execute(
                    delete(TransactionDB).where(
                        TransactionDB.card_id == payload["card_id"]
                    )
                )
                cleanup.execute(
                    delete(CardDB).where(
                        CardDB.id == payload["card_id"]
                    )
                )
                cleanup.commit()
