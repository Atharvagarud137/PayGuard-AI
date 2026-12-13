"""Canonical HMAC-SHA256 signing for synthetic webhook deliveries."""
import hashlib
import hmac
import json


def canonical_event_bytes(event: dict) -> bytes:
    """Serialize the exact signed envelope deterministically."""
    return json.dumps(event, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def sign_webhook(body: bytes, secret: str) -> str:
    if not isinstance(secret, str) or len(secret.encode("utf-8")) < 16:
        raise ValueError("webhook signing secret must contain at least 16 bytes")
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_webhook_signature(body: bytes, signature: str | None, secret: str) -> bool:
    if not isinstance(signature, str) or not signature.startswith("sha256="):
        return False
    expected = sign_webhook(body, secret)
    return hmac.compare_digest(expected, signature)
