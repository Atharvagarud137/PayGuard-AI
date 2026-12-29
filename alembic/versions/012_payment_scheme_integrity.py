"""Harden payment scheme catalogue database invariants.

Revision ID: 012_payment_scheme_integrity
Revises: 011_payment_scheme_catalogue
"""
from typing import Sequence, Union

from alembic import op

revision: str = "012_payment_scheme_integrity"
down_revision: Union[str, Sequence[str], None] = "011_payment_scheme_catalogue"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_check_constraint(
        "ck_payment_schemes_network_code",
        "payment_schemes",
        "network_code IN ('VISA', 'MASTERCARD', 'RUPAY')",
    )
    op.create_check_constraint(
        "ck_payment_schemes_nonblank_text",
        "payment_schemes",
        "length(trim(scheme_id)) > 0 AND length(trim(scheme_name)) > 0 "
        "AND length(trim(primary_region)) > 0",
    )
    op.create_check_constraint(
        "ck_payment_schemes_market_region_consistency",
        "payment_schemes",
        "(market_scope = 'GLOBAL' AND primary_region = 'GLOBAL') OR "
        "(market_scope IN ('REGIONAL', 'DOMESTIC') AND primary_region <> 'GLOBAL')",
    )
    op.create_check_constraint(
        "ck_payment_schemes_domestic_international_support",
        "payment_schemes",
        "market_scope <> 'DOMESTIC' OR supports_international = FALSE",
    )
    op.create_check_constraint(
        "ck_payment_schemes_configuration_shape",
        "payment_schemes",
        "COALESCE((jsonb_typeof(configuration) = 'object' AND configuration ? 'transaction_types' AND configuration ? 'notes' AND configuration - 'transaction_types' - 'notes' = '{}'::jsonb AND jsonb_typeof(configuration->'transaction_types') = 'array' AND jsonb_array_length(configuration->'transaction_types') BETWEEN 1 AND 8 AND jsonb_typeof(configuration->'notes') = 'string' AND length(trim(configuration->>'notes')) BETWEEN 1 AND 500), FALSE)",
    )
    op.create_index(
        "ix_payment_schemes_status_network_type",
        "payment_schemes",
        ["status", "network_code", "card_type"],
    )


def downgrade() -> None:
    op.drop_index("ix_payment_schemes_status_network_type", table_name="payment_schemes")
    op.drop_constraint(
        "ck_payment_schemes_configuration_shape", "payment_schemes", type_="check"
    )
    op.drop_constraint(
        "ck_payment_schemes_domestic_international_support",
        "payment_schemes",
        type_="check",
    )
    op.drop_constraint(
        "ck_payment_schemes_market_region_consistency",
        "payment_schemes",
        type_="check",
    )
    op.drop_constraint(
        "ck_payment_schemes_nonblank_text", "payment_schemes", type_="check"
    )
    op.drop_constraint(
        "ck_payment_schemes_network_code", "payment_schemes", type_="check"
    )
