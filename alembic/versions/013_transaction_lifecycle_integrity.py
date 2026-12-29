"""Enforce transaction lifecycle and monetary state consistency.

Revision ID: 013_transaction_lifecycle_integrity
Revises: 012_payment_scheme_integrity
"""
from typing import Sequence, Union

from alembic import op

revision: str = "013_transaction_lifecycle_integrity"
down_revision: Union[str, Sequence[str], None] = "012_payment_scheme_integrity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_check_constraint(
        "ck_transactions_valid_status",
        "transactions",
        "status IN ('AUTHORIZED', 'DECLINED', 'CAPTURED', 'SETTLED', "
        "'PARTIALLY_REFUNDED', 'REFUNDED')",
    )
    op.create_check_constraint(
        "ck_transactions_lifecycle_amount_consistency",
        "transactions",
        "("
        "status IN ('AUTHORIZED', 'DECLINED') "
        "AND captured_amount = 0 AND settled_amount = 0 AND refunded_amount = 0"
        ") OR ("
        "status = 'CAPTURED' AND captured_amount > 0 "
        "AND settled_amount = 0 AND refunded_amount = 0"
        ") OR ("
        "status = 'SETTLED' AND settled_amount > 0 AND refunded_amount = 0"
        ") OR ("
        "status = 'PARTIALLY_REFUNDED' AND settled_amount > 0 "
        "AND refunded_amount > 0 AND refunded_amount < settled_amount"
        ") OR ("
        "status = 'REFUNDED' AND settled_amount > 0 "
        "AND refunded_amount = settled_amount"
        ")",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_transactions_lifecycle_amount_consistency",
        "transactions",
        type_="check",
    )
    op.drop_constraint(
        "ck_transactions_valid_status",
        "transactions",
        type_="check",
    )
