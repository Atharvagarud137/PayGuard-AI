"""Standalone loopback receiver for synthetic PayGuard webhook demonstrations.

Run with:
    uvicorn app.webhook_receiver:app --host 127.0.0.1 --port 9001

The receiver validates the versioned event envelope and acknowledges it. It
does not perform payment operations or persist/forward the event.
"""
import hmac
import json
import logging
import os

from fastapi import FastAPI, HTTPException, Request

from app.domain.webhooks import WebhookEvent
from app.services.webhook_signing import verify_webhook_signature

logger = logging.getLogger("payguard.webhook_receiver")

app = FastAPI(
    title="PayGuard-AI Synthetic Webhook Receiver",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


@app.post("/webhooks", status_code=202)
async def receive_webhook(request: Request) -> dict[str, str | bool]:
    """Verify the signed raw body, then validate and acknowledge its event."""
    secret = os.getenv("PAYGUARD_WEBHOOK_SIGNING_SECRET")
    if not secret and os.getenv("PAYGUARD_ENV") == "test":
        secret = "payguard-synthetic-ci-signing-key-v1"
    if not secret or len(secret.encode("utf-8")) < 16:
        raise HTTPException(status_code=503, detail="Webhook verification is not configured")
    body = await request.body()
    signature = request.headers.get("X-PayGuard-Signature")
    if not verify_webhook_signature(body, signature, secret):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")
    try:
        event_data = json.loads(body)
        validated = WebhookEvent.model_validate(event_data)
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Invalid synthetic webhook event") from exc

    logger.info(
        "Accepted synthetic webhook event_id=%s event_type=%s",
        validated.event_id,
        validated.event_type.value,
    )
    return {
        "accepted": True,
        "event_id": str(validated.event_id),
        "event_type": validated.event_type.value,
    }
