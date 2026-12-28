from calendar import monthrange
from datetime import date


def parse_card_expiry_date(value: str) -> date:
    """Parse ISO dates and legacy MM/YYYY or MM/YY expiry values.

    Legacy month/year values expire on the final calendar day of that month.
    """
    if not isinstance(value, str):
        raise ValueError("Card expiry date must be a string")
    value = value.strip()
    try:
        return date.fromisoformat(value)
    except ValueError:
        pass

    parts = value.split("/")
    if len(parts) != 2:
        raise ValueError("Card expiry date must use YYYY-MM-DD or MM/YYYY")

    try:
        month = int(parts[0])
        year_text = parts[1]
        year = int(year_text)
    except ValueError as exc:
        raise ValueError("Card expiry date is invalid") from exc

    if len(year_text) == 2:
        year += 2000
    elif len(year_text) != 4:
        raise ValueError("Card expiry year must use two or four digits")

    if month < 1 or month > 12:
        raise ValueError("Card expiry month must be between 1 and 12")

    return date(year, month, monthrange(year, month)[1])
