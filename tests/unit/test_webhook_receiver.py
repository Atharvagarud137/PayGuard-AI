from fastapi.testclient import TestClient

from app.webhook_receiver import app


client = TestClient(app)


def test_local_receiver_accepts_valid_synthetic_event():
    response = client.post(
        "/webhooks",
        json={
            "event_id": "0e7f9d50-2a2a-4f70-b9ac-92f77f2c27a1",
            "event_type": "payment.authorized",
            "schema_version": 1,
            "aggregate_type": "payment_transaction",
            "aggregate_id": "synthetic-transaction-001",
            "occurred_at": "2026-12-09T03:00:00+00:00",
            "correlation_id": "synthetic-correlation-001",
            "payload": {
                "transaction_id": "synthetic-transaction-001",
                "status": "AUTHORIZED",
                "amount": "25.00",
            },
        },
    )

    assert response.status_code == 202
    assert response.json() == {
        "accepted": True,
        "event_id": "0e7f9d50-2a2a-4f70-b9ac-92f77f2c27a1",
        "event_type": "payment.authorized",
    }


def test_local_receiver_rejects_sensitive_event_payload():
    response = client.post(
        "/webhooks",
        json={
            "event_id": "0e7f9d50-2a2a-4f70-b9ac-92f77f2c27a1",
            "event_type": "payment.authorized",
            "schema_version": 1,
            "aggregate_type": "payment_transaction",
            "aggregate_id": "synthetic-transaction-001",
            "occurred_at": "2026-12-09T03:00:00+00:00",
            "payload": {"cvv": "123"},
        },
    )

    assert response.status_code == 422
