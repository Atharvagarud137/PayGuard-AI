def test_authorization_creates_audit_event(
        client,
        issued_card,
):
    """
    Successful authorization should create an audit record.
    """

    response = client.post(
        "/api/v1/transactions/authorize",
        json={
            "card_id": issued_card["card_id"],
            "amount": 1000,
            "merchant_id": "merchant-001",
        },
    )

    assert response.status_code == 200

    transaction_id = response.json()["transaction_id"]

    # Audit endpoint will be added when API wiring is completed.
    audit_response = client.get(
        f"/api/v1/audit/transactions/{transaction_id}"
    )

    assert audit_response.status_code == 200

    events = audit_response.json()

    assert len(events) >= 1

    authorization_events = [
        event
        for event in events
        if event["action"] == "AUTHORIZE"
    ]

    assert len(authorization_events) == 1

    event = authorization_events[0]

    assert event["outcome"] == "SUCCESS"
    assert event["transaction_id"] == transaction_id



def test_request_log_exposes_safe_correlation_id(
        client,
        issued_card,
        caplog,
):
    import logging

    correlation_id = "day18-correlation-regression"
    caplog.set_level(logging.INFO, logger="payguard")

    response = client.post(
        "/api/v1/transactions/authorize",
        json={
            "card_id": issued_card["card_id"],
            "amount": "100.00",
            "merchant_id": "merchant-correlation-test",
        },
        headers={"X-Correlation-ID": correlation_id},
    )

    assert response.status_code == 200
    assert response.headers["X-Correlation-ID"] == correlation_id
    assert f"request_complete correlation_id='{correlation_id}'" in caplog.text
    assert "status_code=200" in caplog.text
    assert issued_card["card_number"] not in caplog.text


def test_declined_authorization_creates_audit_event(
        client,
        issued_card,
):
    """
    A declined authorization should also create an audit record.
    """

    response = client.post(
        "/api/v1/transactions/authorize",
        json={
            "card_id": issued_card["card_id"],
            "amount": 999999,
            "merchant_id": "merchant-001",
        },
    )

    assert response.status_code == 200

    transaction_id = response.json()["transaction_id"]

    audit_response = client.get(
        f"/api/v1/audit/transactions/{transaction_id}"
    )

    assert audit_response.status_code == 200

    events = audit_response.json()

    authorization_events = [
        event
        for event in events
        if event["action"] == "AUTHORIZE"
    ]

    assert len(authorization_events) == 1

    event = authorization_events[0]

    assert event["outcome"] == "DECLINED"
    assert event["transaction_id"] == transaction_id


def test_capture_creates_audit_event(
        client,
        authorized_transaction,
):
    """
    Successful capture should create an audit record.
    """

    transaction_id = authorized_transaction["transaction_id"]

    response = client.post(
        f"/api/v1/transactions/{transaction_id}/capture",
        json={
            "capture_amount": 1000,
        },
    )

    assert response.status_code == 200

    audit_response = client.get(
        f"/api/v1/audit/transactions/{transaction_id}"
    )

    assert audit_response.status_code == 200

    events = audit_response.json()

    capture_events = [
        event
        for event in events
        if event["action"] == "CAPTURE"
    ]

    assert len(capture_events) == 1

    event = capture_events[0]

    assert event["outcome"] == "SUCCESS"
    assert event["transaction_id"] == transaction_id


def test_audit_events_contain_no_raw_card_number(
        client,
        issued_card,
):
    """
    Audit responses must never expose raw card numbers.

    The current mock system stores only masked card numbers, but the
    audit layer should independently avoid recording card numbers.
    """

    response = client.post(
        "/api/v1/transactions/authorize",
        json={
            "card_id": issued_card["card_id"],
            "amount": 100,
            "merchant_id": "merchant-001",
        },
    )

    assert response.status_code == 200

    transaction_id = response.json()["transaction_id"]

    audit_response = client.get(
        f"/api/v1/audit/transactions/{transaction_id}"
    )

    assert audit_response.status_code == 200

    events = audit_response.json()

    serialized_events = str(events)

    assert issued_card["card_number"] not in serialized_events


def test_audit_integrity_endpoint_reports_a_valid_chain(
        client,
        issued_card,
):
    authorization = client.post(
        "/api/v1/transactions/authorize",
        json={
            "card_id": issued_card["card_id"],
            "amount": 100,
            "merchant_id": "merchant-audit-integrity",
        },
    )
    assert authorization.status_code == 200

    response = client.get("/api/v1/audit/integrity")

    assert response.status_code == 200
    assert response.json()["valid"] is True
    assert response.json()["event_count"] >= 1
    assert response.json()["first_invalid_sequence"] is None


def _create_committed_audit_event():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as client:
        card_response = client.post(
            "/api/v1/cards",
            json={
                "cardholder_name": "Synthetic Audit Test User",
                "network": "VISA",
                "initial_balance": "5000.00",
                "expiry_date": "2030-12-31",
            },
        )
        assert card_response.status_code == 201
        card_id = card_response.json()["card_id"]
        authorization = client.post(
            "/api/v1/transactions/authorize",
            json={
                "card_id": card_id,
                "amount": 100,
                "merchant_id": "merchant-audit-maintenance-test",
            },
        )
        assert authorization.status_code == 200
    return card_id


def _cleanup_committed_audit_test_card(test_engine, card_id):
    from sqlalchemy import delete
    from sqlalchemy.orm import Session

    from app.database_models import CardDB, TransactionDB

    with Session(test_engine) as db:
        db.execute(
            delete(TransactionDB).where(TransactionDB.card_id == card_id)
        )
        db.execute(delete(CardDB).where(CardDB.id == card_id))
        db.commit()


def test_audit_rows_reject_updates_deletes_and_truncate(
        test_engine,
        migration_engine,
):
    import pytest
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError
    from sqlalchemy.orm import Session

    card_id = _create_committed_audit_event()
    try:
        with Session(test_engine) as db:
            audit_event_id = db.execute(
                text(
                    "SELECT id FROM audit_events "
                    "ORDER BY chain_sequence DESC LIMIT 1"
                )
            ).scalar_one()

        # Use the migration-owner connection to prove the trigger, rather than
        # runtime table privileges, rejects mutation attempts.
        with migration_engine.connect() as maintenance:
            with maintenance.begin():
                with pytest.raises(DBAPIError):
                    with maintenance.begin_nested():
                        maintenance.execute(
                            text(
                                "UPDATE audit_events SET message='tampered' "
                                "WHERE id=:event_id"
                            ),
                            {"event_id": audit_event_id},
                        )

                # A caller-settable custom GUC must not grant a delete exception.
                maintenance.execute(
                    text(
                        "SELECT set_config("
                        "'payguard.allow_audit_delete', 'on', true)"
                    )
                )
                with pytest.raises(DBAPIError):
                    with maintenance.begin_nested():
                        maintenance.execute(
                            text("DELETE FROM audit_events WHERE id=:event_id"),
                            {"event_id": audit_event_id},
                        )

                with pytest.raises(DBAPIError):
                    with maintenance.begin_nested():
                        maintenance.execute(text("TRUNCATE TABLE audit_events"))
    finally:
        _cleanup_committed_audit_test_card(test_engine, card_id)


def test_audit_hash_chain_detects_out_of_band_tampering(
        test_engine,
        migration_engine,
):
    from sqlalchemy import text
    from sqlalchemy.orm import Session

    from app.repositories.postgres_audit_repository import (
        PostgresAuditRepository,
    )

    card_id = _create_committed_audit_event()
    try:
        with Session(test_engine) as db:
            original = db.execute(
                text(
                    "SELECT id, message FROM audit_events "
                    "WHERE chain_sequence=1"
                )
            ).one()

        # Only the migration owner can disable a trigger. This simulates an
        # out-of-band privileged database compromise, not a runtime operation.
        with migration_engine.begin() as maintenance:
            maintenance.execute(
                text(
                    "ALTER TABLE audit_events "
                    "DISABLE TRIGGER audit_events_prevent_mutation"
                )
            )
            maintenance.execute(
                text(
                    "UPDATE audit_events SET message='out-of-band modification' "
                    "WHERE id=:event_id"
                ),
                {"event_id": original.id},
            )
            maintenance.execute(
                text(
                    "ALTER TABLE audit_events "
                    "ENABLE TRIGGER audit_events_prevent_mutation"
                )
            )

        with Session(test_engine) as db:
            result = PostgresAuditRepository(db).verify_integrity()

        assert result["valid"] is False
        assert result["first_invalid_sequence"] == 1

        # Restore the synthetic test row so later tests see a valid chain.
        with migration_engine.begin() as maintenance:
            maintenance.execute(
                text(
                    "ALTER TABLE audit_events "
                    "DISABLE TRIGGER audit_events_prevent_mutation"
                )
            )
            maintenance.execute(
                text(
                    "UPDATE audit_events SET message=:message WHERE id=:event_id"
                ),
                {"message": original.message, "event_id": original.id},
            )
            maintenance.execute(
                text(
                    "ALTER TABLE audit_events "
                    "ENABLE TRIGGER audit_events_prevent_mutation"
                )
            )

        with Session(test_engine) as db:
            restored = PostgresAuditRepository(db).verify_integrity()
        assert restored["valid"] is True
    finally:
        _cleanup_committed_audit_test_card(test_engine, card_id)


def test_test_reset_preserves_append_only_audit_events(
        client,
        issued_card,
):
    authorization = client.post(
        "/api/v1/transactions/authorize",
        json={
            "card_id": issued_card["card_id"],
            "amount": 100,
            "merchant_id": "merchant-audit-reset",
        },
    )
    assert authorization.status_code == 200

    before = client.get("/api/v1/audit/integrity")
    assert before.json()["event_count"] >= 1

    from app.config import settings

    reset = client.post(
        "/api/v1/test/reset",
        headers={"X-Test-Reset-Token": settings.test_reset_token},
    )
    assert reset.status_code == 200

    after = client.get("/api/v1/audit/integrity")
    assert after.status_code == 200
    assert after.json()["valid"] is True
    assert after.json()["event_count"] == before.json()["event_count"]
    assert after.json()["first_invalid_sequence"] is None
