from fastapi import HTTPException


LEGACY_FAILURES = {
    "TIMEOUT": (504, "Simulated timeout occurred"),
    "NETWORK_ERROR": (502, "Simulated network error"),
    "INVALID_RESPONSE": (500, "Simulated invalid response"),
}

PRE_MUTATION = "PRE_MUTATION"
PRE_COMMIT = "PRE_COMMIT"
POST_COMMIT_RESPONSE_LOSS = "POST_COMMIT_RESPONSE_LOSS"
_AUTHORIZATION_STAGES = frozenset({PRE_MUTATION, PRE_COMMIT, POST_COMMIT_RESPONSE_LOSS})


def validate_simulated_failure(
        value: str | None,
        *,
        enabled: bool,
        operation: str,
        idempotency_key: str | None,
) -> str | None:
    """Validate a fixed fault value and return its authorization stage, if any."""
    if value is None or not value.strip():
        return None

    if not enabled:
        raise HTTPException(
            status_code=403,
            detail="Failure simulation is disabled in this environment",
        )

    failure = value.strip().upper()
    if failure in LEGACY_FAILURES:
        status_code, detail = LEGACY_FAILURES[failure]
        raise HTTPException(status_code=status_code, detail=detail)

    if failure in _AUTHORIZATION_STAGES:
        if operation != "authorize":
            raise HTTPException(
                status_code=422,
                detail=f"{failure} is supported only for authorization",
            )
        if failure == POST_COMMIT_RESPONSE_LOSS and (
            not idempotency_key or not idempotency_key.strip()
        ):
            raise HTTPException(
                status_code=422,
                detail=(
                    "POST_COMMIT_RESPONSE_LOSS requires a non-empty "
                    "Idempotency-Key"
                ),
            )
        return failure

    raise HTTPException(
        status_code=422,
        detail="Unsupported failure simulation value",
    )
