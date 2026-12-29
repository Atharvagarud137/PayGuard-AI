import pytest
from sqlalchemy.exc import IntegrityError

from app.database_models import TransactionDB


def _transaction(card_id, **overrides):
    values = {
        "id": "tx-integrity-test",
        "card_id": card_id,
        "merchant_id": "merchant-test",
        "authorized_amount": "100.00",
        "captured_amount": "0.00",
        "settled_amount": "0.00",
        "refunded_amount": "0.00",
        "status": "AUTHORIZED",
        "version": 1,
    }
    values.update(overrides)
    return TransactionDB(**values)


@pytest.mark.parametrize(
    "overrides",
    [
        {"status": "UNKNOWN"},
        {"status": "CAPTURED"},
        {"status": "CAPTURED", "captured_amount": "100.00",
         "settled_amount": "1.00"},
        {"status": "SETTLED", "captured_amount": "100.00",
         "settled_amount": "0.00"},
        {"status": "PARTIALLY_REFUNDED", "captured_amount": "100.00",
         "settled_amount": "100.00", "refunded_amount": "100.00"},
        {"status": "REFUNDED", "captured_amount": "100.00",
         "settled_amount": "100.00", "refunded_amount": "99.00"},
        {"status": "AUTHORIZED", "captured_amount": "1.00"},
    ],
)
def test_database_rejects_inconsistent_transaction_lifecycle(
    db_session,
    issued_card,
    overrides,
):
    db_session.add(_transaction(issued_card["card_id"], **overrides))
    with pytest.raises(IntegrityError):
        db_session.flush()


@pytest.mark.parametrize(
    "overrides",
    [
        {"status": "AUTHORIZED"},
        {"status": "DECLINED"},
        {"status": "CAPTURED", "captured_amount": "40.00"},
        {"status": "SETTLED", "captured_amount": "100.00",
         "settled_amount": "80.00"},
        {"status": "PARTIALLY_REFUNDED", "captured_amount": "100.00",
         "settled_amount": "80.00", "refunded_amount": "20.00"},
        {"status": "REFUNDED", "captured_amount": "100.00",
         "settled_amount": "80.00", "refunded_amount": "80.00"},
    ],
)
def test_database_accepts_valid_transaction_lifecycle_states(
    db_session,
    issued_card,
    overrides,
):
    db_session.add(_transaction(issued_card["card_id"], **overrides))
    db_session.flush()
