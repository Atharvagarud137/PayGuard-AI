from fastapi import HTTPException


LEGACY_FAILURES = {
    "TIMEOUT": (504, "Simulated timeout occurred"),
    "NETWORK_ERROR": (502, "Simulated network error"),
    "INVALID_RESPONSE": (500, "Simulated invalid response"),
}

POST_COMMIT_RESPONSE_LOSS = "POST_COMMIT_RESPONSE_LOSS"


def validate_simulated_failure(
        value: str | None,
        *,
        enabled: bool,
        operation: str,
        idempotency_key: str | None,
) -> bool:
    """Validate a fixed failure value; return True for deferred post-commit loss."""
    if value is None or not value.strip():
        return False

    if not enabled:
        raise HTTPException(
            status_code=403,
            detail="Failure simulation is disabled in this environment",
        )

    failure = value.strip().upper()
    if failure in LEGACY_FAILURES:
        status_code, detail = LEGACY_FAILURES[failure]
        raise HTTPException(status_code=status_code, detail=detail)

    if failure == POST_COMMIT_RESPONSE_LOSS:
        if operation != "authorize":
            raise HTTPException(
                status_code=422,
                detail=(
                    "POST_COMMIT_RESPONSE_LOSS is supported only for "
                    "authorization"
                ),
            )
        if not idempotency_key or not idempotency_key.strip():
            raise HTTPException(
                status_code=422,
                detail=(
                    "POST_COMMIT_RESPONSE_LOSS requires a non-empty "
                    "Idempotency-Key"
                ),
            )
        return True

    raise HTTPException(
        status_code=422,
        detail="Unsupported failure simulation value",
    )
