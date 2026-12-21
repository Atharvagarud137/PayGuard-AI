"""Deterministic synthetic merchant adapter used only by the sample scenario."""
from decimal import Decimal


def _verify_request(parameters: dict, _outputs: dict[str, dict]) -> dict:
    merchant_id = parameters.get("merchant_id")
    amount = parameters.get("amount")
    currency = parameters.get("currency")
    if merchant_id != "sample-merchant-001":
        raise ValueError("unknown synthetic merchant")
    if not isinstance(amount, Decimal) or not amount.is_finite() or amount <= 0:
        raise ValueError("amount must be a positive finite Decimal")
    if currency != "USD":
        raise ValueError("sample merchant accepts USD only")
    return {"merchant_request_status": "accepted", "merchant_id": merchant_id, "currency": currency}


def build_handlers() -> dict:
    """Return handlers for the fixed, non-networked sample merchant contract."""
    from app.domain.scenarios import ScenarioAction
    return {ScenarioAction.VERIFY: _verify_request}
