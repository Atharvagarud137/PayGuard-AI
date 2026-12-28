"""Create versioned payment scheme catalogue.

Revision ID: 011_payment_scheme_catalogue
Revises: 010_merchant_model
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "011_payment_scheme_catalogue"
down_revision: Union[str, Sequence[str], None] = "010_merchant_model"
branch_labels = None
depends_on = None

SCHEMES = [
    ("visa_debit", "Visa Debit", "VISA", "DEBIT", "GLOBAL", "GLOBAL", "BANK_ACCOUNT",
     True, True, {"transaction_types": ["PURCHASE", "REFUND", "REVERSAL"], "notes": "Synthetic global debit profile."}),
    ("visa_credit", "Visa Credit", "VISA", "CREDIT", "GLOBAL", "GLOBAL", "CREDIT_LINE",
     True, True, {"transaction_types": ["PURCHASE", "REFUND", "REVERSAL", "AUTHORIZATION_HOLD"], "notes": "Synthetic global credit profile."}),
    ("mastercard_debit", "Mastercard Debit", "MASTERCARD", "DEBIT", "GLOBAL", "GLOBAL", "BANK_ACCOUNT",
     True, True, {"transaction_types": ["PURCHASE", "REFUND", "REVERSAL"], "notes": "Synthetic global debit profile."}),
    ("mastercard_credit", "Mastercard Credit", "MASTERCARD", "CREDIT", "GLOBAL", "GLOBAL", "CREDIT_LINE",
     True, True, {"transaction_types": ["PURCHASE", "REFUND", "REVERSAL", "AUTHORIZATION_HOLD"], "notes": "Synthetic global credit profile."}),
    ("rupay_debit", "RuPay Debit", "RUPAY", "DEBIT", "DOMESTIC", "IN", "BANK_ACCOUNT",
     True, False, {"transaction_types": ["PURCHASE", "REFUND", "REVERSAL"], "notes": "India-first domestic synthetic debit profile. International acceptance is product and partner dependent."}),
    ("rupay_credit", "RuPay Credit", "RUPAY", "CREDIT", "DOMESTIC", "IN", "CREDIT_LINE",
     True, False, {"transaction_types": ["PURCHASE", "REFUND", "REVERSAL", "AUTHORIZATION_HOLD"], "notes": "India-first domestic synthetic credit profile. RuPay credit-on-UPI is a separate payment-method integration and is not modelled here."}),
]

def upgrade() -> None:
    op.create_table(
        "payment_schemes",
        sa.Column("scheme_id", sa.String(64), nullable=False),
        sa.Column("scheme_name", sa.String(120), nullable=False),
        sa.Column("network_code", sa.String(40), nullable=False),
        sa.Column("card_type", sa.String(16), nullable=False),
        sa.Column("market_scope", sa.String(20), nullable=False),
        sa.Column("primary_region", sa.String(16), nullable=False),
        sa.Column("funding_model", sa.String(24), nullable=False),
        sa.Column("supports_domestic", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("supports_international", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(16), nullable=False, server_default=sa.text("'ACTIVE'")),
        sa.Column("configuration", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.PrimaryKeyConstraint("scheme_id", name="pk_payment_schemes"),
        sa.UniqueConstraint("network_code", "card_type", "primary_region", name="uq_payment_schemes_network_type_region"),
        sa.CheckConstraint("card_type IN ('DEBIT', 'CREDIT')", name="ck_payment_schemes_card_type"),
        sa.CheckConstraint("market_scope IN ('GLOBAL', 'REGIONAL', 'DOMESTIC')", name="ck_payment_schemes_market_scope"),
        sa.CheckConstraint("funding_model IN ('BANK_ACCOUNT', 'CREDIT_LINE')", name="ck_payment_schemes_funding_model"),
        sa.CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="ck_payment_schemes_status"),
        sa.CheckConstraint("(card_type = 'DEBIT' AND funding_model = 'BANK_ACCOUNT') OR (card_type = 'CREDIT' AND funding_model = 'CREDIT_LINE')", name="ck_payment_schemes_funding_matches_type"),
    )
    op.create_index("ix_payment_schemes_network_status", "payment_schemes", ["network_code", "status"])
    op.create_index("ix_payment_schemes_card_type_status", "payment_schemes", ["card_type", "status"])
    payment_schemes = sa.table(
        "payment_schemes",
        sa.column("scheme_id", sa.String), sa.column("scheme_name", sa.String),
        sa.column("network_code", sa.String), sa.column("card_type", sa.String),
        sa.column("market_scope", sa.String), sa.column("primary_region", sa.String),
        sa.column("funding_model", sa.String), sa.column("supports_domestic", sa.Boolean),
        sa.column("supports_international", sa.Boolean), sa.column("status", sa.String),
        sa.column("configuration", postgresql.JSONB),
    )
    op.bulk_insert(payment_schemes, [
        {"scheme_id": row[0], "scheme_name": row[1], "network_code": row[2],
         "card_type": row[3], "market_scope": row[4], "primary_region": row[5],
         "funding_model": row[6], "supports_domestic": row[7],
         "supports_international": row[8], "status": "ACTIVE", "configuration": row[9]}
        for row in SCHEMES
    ])
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'payguard_app') THEN
                REVOKE ALL PRIVILEGES ON TABLE public.payment_schemes FROM payguard_app, PUBLIC;
                GRANT SELECT ON TABLE public.payment_schemes TO payguard_app;
            END IF;
        END
        $$
    """)

def downgrade() -> None:
    op.drop_index("ix_payment_schemes_card_type_status", table_name="payment_schemes")
    op.drop_index("ix_payment_schemes_network_status", table_name="payment_schemes")
    op.drop_table("payment_schemes")
