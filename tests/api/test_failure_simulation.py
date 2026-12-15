import json
from dataclasses import replace
from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select

from app import main
from app.config import settings
from app.database_models import (
    AuditEventDB,
    CardDB,
    IdempotencyRecordDB,
    TransactionDB,
    TransactionEventDB,
    WebhookEventDB,
)


def test_post_commit_response_loss_preserves_commit_and_replays(
        client,
        issued_card,
        db_session,
):
    key = "post-commit-loss-authorization-001"
    payload = {
        "card_id": issued_card["card_id"],
        "amount": "1000.00",
        "merchant_id": "merchant-post-commit-loss-001",
    }
    fault_headers = {
        "Idempotency-Key": key,
        "X-Simulate-Failure": "POST_COMMIT_RESPONSE_LOSS",
    }

    first = client.post(
        "/api/v1/transactions/authorize",
        json=payload,
        headers=fault_headers,
    )
    assert first.status_code == 504
    assert first.json()["detail"] == (
        "Simulated response loss after authorization commit"
    )

    card = db_session.get(CardDB, issued_card["card_id"])
    assert card is not None
    assert card.balance == Decimal("4000.00")

    idempotency_record = db_session.execute(
        select(IdempotencyRecordDB).where(
            IdempotencyRecordDB.idempotency_key == key
        )
    ).scalar_one()
    stored_response = json.loads(idempotency_record.response_json)
    transaction_id = stored_response["transaction_id"]

    transaction = db_session.get(TransactionDB, transaction_id)
    assert transaction is not None
    assert transaction.status == "AUTHORIZED"
    assert transaction.authorized_amount == Decimal("1000.00")

    audit_records = db_session.execute(
        select(AuditEventDB).where(
            AuditEventDB.transaction_id == transaction_id
        )
    ).scalars().all()
    assert len(audit_records) == 1
    assert audit_records[0].metadata_json["action"] == "AUTHORIZE"
    assert audit_records[0].metadata_json["outcome"] == "SUCCESS"

    lifecycle_events = db_session.execute(
        select(TransactionEventDB).where(
            TransactionEventDB.transaction_id == transaction_id
        )
    ).scalars().all()
    assert len(lifecycle_events) >= 1

    retry = client.post(
        "/api/v1/transactions/authorize",
        json=payload,
        headers={"Idempotency-Key": key},
    )
    assert retry.status_code == 200
    assert retry.json() == stored_response

    card_after_retry = db_session.get(CardDB, issued_card["card_id"])
    assert card_after_retry is not None
    assert card_after_retry.balance == Decimal("4000.00")

    transactions = db_session.execute(
        select(TransactionDB).where(
            TransactionDB.card_id == issued_card["card_id"]
        )
    ).scalars().all()
    assert len(transactions) == 1

    audit_after_retry = db_session.execute(
        select(AuditEventDB).where(
            AuditEventDB.transaction_id == transaction_id
        )
    ).scalars().all()
    assert len(audit_after_retry) == 1

    idempotency_records = db_session.execute(
        select(IdempotencyRecordDB).where(
            IdempotencyRecordDB.idempotency_key == key
        )
    ).scalars().all()
    assert len(idempotency_records) == 1


def test_post_commit_response_loss_requires_idempotency_key(
        client,
        issued_card,
        db_session,
):
    response = client.post(
        "/api/v1/transactions/authorize",
        json={
            "card_id": issued_card["card_id"],
            "amount": "100.00",
            "merchant_id": "merchant-post-commit-missing-key",
        },
        headers={"X-Simulate-Failure": "POST_COMMIT_RESPONSE_LOSS"},
    )

    assert response.status_code == 422
    card = db_session.get(CardDB, issued_card["card_id"])
    assert card is not None
    assert card.balance == Decimal("5000.00")
    assert db_session.execute(
        select(TransactionDB).where(
            TransactionDB.card_id == issued_card["card_id"]
        )
    ).scalars().all() == []


def test_post_commit_response_loss_rejected_for_unsupported_operation(
        client,
):
    response = client.post(
        "/api/v1/cards",
        json={
            "cardholder_name": "Synthetic Failure Test User",
            "network": "VISA",
            "initial_balance": "100.00",
            "expiry_date": "12/2030",
        },
        headers={"X-Simulate-Failure": "POST_COMMIT_RESPONSE_LOSS"},
    )
    assert response.status_code == 422


def test_unknown_failure_simulation_value_is_rejected(
        client,
        issued_card,
):
    response = client.post(
        "/api/v1/transactions/authorize",
        json={
            "card_id": issued_card["card_id"],
            "amount": "100.00",
            "merchant_id": "merchant-unknown-fault",
        },
        headers={"X-Simulate-Failure": "UNLISTED_FAILURE"},
    )
    assert response.status_code == 422


def test_post_commit_failure_simulation_is_disabled_in_production(
        monkeypatch,
):
    monkeypatch.setattr(
        main,
        "settings",
        replace(
            settings,
            environment="production",
            failure_simulation_enabled=False,
        ),
    )

    with pytest.raises(HTTPException) as error:
        main.check_simulated_failure(
            "POST_COMMIT_RESPONSE_LOSS",
            operation="authorize",
            idempotency_key="synthetic-production-test-key",
        )
    assert error.value.status_code == 403


@pytest.mark.parametrize(
    ("stage", "expected_status", "expected_detail"),
    [
        ("PRE_MUTATION", 504, "Simulated failure before authorization mutation"),
        ("PRE_COMMIT", 500, "Simulated failure before authorization commit"),
    ],
)
def test_authorization_stage_faults_roll_back_all_staged_records(
        client,
        issued_card,
        db_session,
        stage,
        expected_status,
        expected_detail,
):
    key = f"stage-fault-{stage.lower()}-authorization"
    payload = {
        "card_id": issued_card["card_id"],
        "amount": "1000.00",
        "merchant_id": f"merchant-{stage.lower()}",
    }
    audit_count_before = db_session.scalar(
        select(func.count()).select_from(AuditEventDB)
    )
    webhook_count_before = db_session.scalar(
        select(func.count()).select_from(WebhookEventDB)
    )

    response = client.post(
        "/api/v1/transactions/authorize",
        json=payload,
        headers={
            "Idempotency-Key": key,
            "X-Simulate-Failure": stage,
        },
    )

    assert response.status_code == expected_status
    assert response.json()["detail"] == expected_detail
    db_session.expire_all()
    card = db_session.get(CardDB, issued_card["card_id"])
    assert card is not None
    assert card.balance == Decimal("5000.00")
    assert db_session.execute(
        select(TransactionDB).where(TransactionDB.card_id == issued_card["card_id"])
    ).scalars().all() == []
    assert db_session.execute(
        select(IdempotencyRecordDB).where(IdempotencyRecordDB.idempotency_key == key)
    ).scalars().all() == []
    assert db_session.scalar(select(func.count()).select_from(AuditEventDB)) == audit_count_before
    assert db_session.scalar(select(func.count()).select_from(WebhookEventDB)) == webhook_count_before


def test_stage_aware_faults_are_authorization_only():
    for stage in ("PRE_MUTATION", "PRE_COMMIT"):
        with pytest.raises(HTTPException) as error:
            main.check_simulated_failure(
                stage,
                operation="capture",
                idempotency_key="synthetic-capture-key",
            )
        assert error.value.status_code == 422

