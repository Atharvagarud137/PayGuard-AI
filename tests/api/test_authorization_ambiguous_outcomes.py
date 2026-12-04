from sqlalchemy import select

from app.database_models import (
    AuditEventDB,
    CardDB,
    IdempotencyRecordDB,
    TransactionDB,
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
            AuditEventDB.transaction_id == transactions[0].transaction_id
        )
    ).scalars().all()
    assert len(audit_events) == 1
    assert retry.json()["transaction_id"] == transactions[0].transaction_id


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
