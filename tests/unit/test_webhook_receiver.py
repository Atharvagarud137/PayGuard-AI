from fastapi.testclient import TestClient
import json
import os

from app.services.webhook_signing import canonical_event_bytes, sign_webhook
from app.webhook_receiver import app

client = TestClient(app)
SECRET = "payguard-synthetic-ci-signing-key-v1"


def _event():
    return {
        "event_id": "0e7f9d50-2a2a-4f70-b9ac-92f77f2c27a1",
        "event_type": "payment.authorized",
        "schema_version": 1,
        "aggregate_type": "payment_transaction",
        "aggregate_id": "synthetic-transaction-001",
        "occurred_at": "2026-12-09T03:00:00+00:00",
        "correlation_id": "synthetic-correlation-001",
        "payload": {"transaction_id": "synthetic-transaction-001", "status": "AUTHORIZED", "amount": "25.00"},
    }


def _post(event, secret=SECRET):
    body = canonical_event_bytes(event)
    return client.post("/webhooks", content=body, headers={
        "Content-Type": "application/json",
        "X-PayGuard-Signature": sign_webhook(body, secret),
    })


def test_local_receiver_accepts_valid_signed_synthetic_event(monkeypatch):
    monkeypatch.setenv("PAYGUARD_WEBHOOK_SIGNING_SECRET", SECRET)
    response = _post(_event())
    assert response.status_code == 202
    assert response.json() == {"accepted": True, "event_id": _event()["event_id"], "event_type": "payment.authorized"}


def test_local_receiver_rejects_invalid_signature(monkeypatch):
    monkeypatch.setenv("PAYGUARD_WEBHOOK_SIGNING_SECRET", SECRET)
    body = canonical_event_bytes(_event())
    response = client.post("/webhooks", content=body, headers={
        "Content-Type": "application/json", "X-PayGuard-Signature": "sha256=" + "0" * 64,
    })
    assert response.status_code == 401


def test_local_receiver_rejects_tampered_body(monkeypatch):
    monkeypatch.setenv("PAYGUARD_WEBHOOK_SIGNING_SECRET", SECRET)
    body = canonical_event_bytes(_event())
    tampered = body.replace(b"25.00", b"99.00")
    response = client.post("/webhooks", content=tampered, headers={
        "Content-Type": "application/json", "X-PayGuard-Signature": sign_webhook(body, SECRET),
    })
    assert response.status_code == 401


def test_local_receiver_rejects_sensitive_event_payload(monkeypatch):
    monkeypatch.setenv("PAYGUARD_WEBHOOK_SIGNING_SECRET", SECRET)
    event = _event()
    event["payload"] = {"cvv": "123"}
    response = _post(event)
    assert response.status_code == 422
