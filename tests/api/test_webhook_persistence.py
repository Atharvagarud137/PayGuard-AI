from datetime import datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.database_models import WebhookDeliveryDB, WebhookEventDB


def test_webhook_event_and_delivery_records_persist(db_session):
    event_id = str(uuid4())
    event = WebhookEventDB(
        event_id=event_id,
        event_type="payment.authorized",
        schema_version=1,
        aggregate_type="payment_transaction",
        aggregate_id=str(uuid4()),
        payload_json={"transaction_id": str(uuid4()), "amount": "25.00"},
        occurred_at=datetime.now(timezone.utc),
    )
    delivery = WebhookDeliveryDB(
        delivery_id=str(uuid4()),
        event_id=event_id,
        destination_id="local-receiver",
        status="pending",
        attempt_count=0,
    )
    db_session.add(event)
    db_session.flush()
    db_session.add(delivery)
    db_session.flush()

    stored_event = db_session.get(WebhookEventDB, event_id)
    stored_delivery = db_session.get(WebhookDeliveryDB, delivery.delivery_id)
    assert stored_event.payload_json["amount"] == "25.00"
    assert stored_delivery.status == "pending"
    assert stored_delivery.attempt_count == 0


def test_webhook_delivery_rejects_duplicate_event_destination(db_session):
    event_id = str(uuid4())
    db_session.add(WebhookEventDB(
        event_id=event_id,
        event_type="payment.authorized",
        schema_version=1,
        aggregate_type="payment_transaction",
        aggregate_id=str(uuid4()),
        payload_json={},
        occurred_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),
    ))
    db_session.flush()
    for _ in range(2):
        db_session.add(WebhookDeliveryDB(
            delivery_id=str(uuid4()),
            event_id=event_id,
            destination_id="local-receiver",
            status="pending",
            attempt_count=0,
        ))
        if _ == 0:
            db_session.flush()
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_runtime_webhook_privileges_preserve_event_immutability(db_session):
    privileges = db_session.execute(text("""
        SELECT
            has_table_privilege(current_user, 'public.webhook_events', 'SELECT') AS event_read,
            has_table_privilege(current_user, 'public.webhook_events', 'INSERT') AS event_insert,
            has_table_privilege(current_user, 'public.webhook_events', 'UPDATE') AS event_update,
            has_table_privilege(current_user, 'public.webhook_events', 'DELETE') AS event_delete,
            has_table_privilege(current_user, 'public.webhook_deliveries', 'SELECT') AS delivery_read,
            has_table_privilege(current_user, 'public.webhook_deliveries', 'INSERT') AS delivery_insert,
            has_table_privilege(current_user, 'public.webhook_deliveries', 'UPDATE') AS delivery_table_update,
            has_column_privilege(current_user, 'public.webhook_deliveries', 'status', 'UPDATE') AS delivery_status_update,
            has_column_privilege(current_user, 'public.webhook_deliveries', 'attempt_count', 'UPDATE') AS delivery_attempt_update,
            has_table_privilege(current_user, 'public.webhook_deliveries', 'DELETE') AS delivery_delete
    """)).mappings().one()
    assert privileges["event_read"] is True
    assert privileges["event_insert"] is True
    assert privileges["event_update"] is False
    assert privileges["event_delete"] is False
    assert privileges["delivery_read"] is True
    assert privileges["delivery_insert"] is True
    assert privileges["delivery_table_update"] is False
    assert privileges["delivery_status_update"] is True
    assert privileges["delivery_attempt_update"] is True
    assert privileges["delivery_delete"] is False



def test_authorization_commits_payment_and_outbox_together(
        client,
        issued_card,
        db_session,
):
    from sqlalchemy import select

    from app.database_models import WebhookDeliveryDB

    response = client.post(
        "/api/v1/transactions/authorize",
        json={
            "card_id": issued_card["card_id"],
            "amount": "125.00",
            "merchant_id": "synthetic-merchant",
        },
    )
    assert response.status_code == 200
    transaction_id = response.json()["transaction_id"]

    event = db_session.execute(
        select(WebhookEventDB).where(
            WebhookEventDB.aggregate_id == transaction_id
        )
    ).scalar_one()
    delivery = db_session.execute(
        select(WebhookDeliveryDB).where(
            WebhookDeliveryDB.event_id == event.event_id
        )
    ).scalar_one()

    assert event.event_type == "payment.authorized"
    assert event.payload_json == {
        "transaction_id": transaction_id,
        "status": "AUTHORIZED",
        "merchant_id": "synthetic-merchant",
        "authorized_amount": "125.00",
        "captured_amount": "0.00",
        "settled_amount": "0.00",
        "refunded_amount": "0.00",
    }
    assert delivery.destination_id == "local-receiver"
    assert delivery.status == "pending"
    assert delivery.attempt_count == 0


def test_authorization_rolls_back_payment_and_outbox_on_outbox_failure(
        client,
        issued_card,
        db_session,
        monkeypatch,
):
    from fastapi import HTTPException
    from sqlalchemy import func, select

    from app import main as main_module
    from app.database_models import CardDB, TransactionDB, WebhookDeliveryDB
    from app.services.webhook_outbox import enqueue_payment_webhook as enqueue

    original_balance = db_session.get(CardDB, issued_card["card_id"]).balance
    existing_event_count = db_session.execute(
        select(func.count()).select_from(WebhookEventDB)
    ).scalar_one()
    existing_delivery_count = db_session.execute(
        select(func.count()).select_from(WebhookDeliveryDB)
    ).scalar_one()

    def fail_after_outbox_flush(*args, **kwargs):
        enqueue(*args, **kwargs)
        raise HTTPException(
            status_code=503,
            detail="Synthetic outbox persistence failure",
        )

    monkeypatch.setattr(
        main_module,
        "enqueue_payment_webhook",
        fail_after_outbox_flush,
    )
    response = client.post(
        "/api/v1/transactions/authorize",
        json={
            "card_id": issued_card["card_id"],
            "amount": "125.00",
            "merchant_id": "synthetic-merchant",
        },
    )

    assert response.status_code == 503
    assert db_session.get(CardDB, issued_card["card_id"]).balance == original_balance
    assert db_session.execute(
        select(func.count()).select_from(TransactionDB)
    ).scalar_one() == 0
    assert db_session.execute(
        select(func.count()).select_from(WebhookEventDB)
    ).scalar_one() == existing_event_count
    assert db_session.execute(
        select(func.count()).select_from(WebhookDeliveryDB)
    ).scalar_one() == existing_delivery_count
