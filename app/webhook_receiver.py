"""Standalone loopback receiver for synthetic PayGuard webhook demonstrations.

Run with:
    uvicorn app.webhook_receiver:app --host 127.0.0.1 --port 9001

The receiver validates the versioned event envelope and acknowledges it. It
does not perform payment operations or persist/forward the event.
"""
import logging

from fastapi import FastAPI, HTTPException

from app.domain.webhooks import WebhookEvent

logger = logging.getLogger("payguard.webhook_receiver")

app = FastAPI(
    title="PayGuard-AI Synthetic Webhook Receiver",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


@app.post("/webhooks", status_code=202)
def receive_webhook(event: WebhookEvent) -> dict[str, str | bool]:
    """Validate and acknowledge one synthetic webhook event."""
    try:
        validated = WebhookEvent.model_validate(event.model_dump())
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
