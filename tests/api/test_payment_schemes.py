import pytest
from pydantic import ValidationError

from app.database_models import PaymentSchemeDB
from app.routes.schemes import PaymentSchemeResponse


def test_payment_scheme_catalogue_lists_seeded_india_first_profiles(client):
    response = client.get("/api/v1/schemes")
    assert response.status_code == 200
    schemes = response.json()
    scheme_ids = {item["scheme_id"] for item in schemes}
    assert {
        "visa_debit", "visa_credit",
        "mastercard_debit", "mastercard_credit",
        "rupay_debit", "rupay_credit",
    }.issubset(scheme_ids)
    assert len([item for item in schemes if item["network_code"] == "VISA"]) == 2
    assert {item["card_type"] for item in schemes if item["network_code"] == "VISA"} == {"DEBIT", "CREDIT"}


def test_payment_scheme_catalogue_filters_by_card_type_and_network(client):
    response = client.get("/api/v1/schemes", params={"card_type": "DEBIT", "network": "RUPAY"})
    assert response.status_code == 200
    schemes = response.json()
    assert len(schemes) == 1
    assert schemes[0]["scheme_id"] == "rupay_debit"


def test_payment_scheme_detail_returns_validated_configuration(client):
    response = client.get("/api/v1/schemes/visa_credit")
    assert response.status_code == 200
    scheme = response.json()
    assert scheme["network_code"] == "VISA"
    assert scheme["card_type"] == "CREDIT"
    assert scheme["funding_model"] == "CREDIT_LINE"
    assert "AUTHORIZATION_HOLD" in scheme["configuration"]["transaction_types"]


def test_missing_payment_scheme_returns_404(client):
    response = client.get("/api/v1/schemes/not-a-scheme")
    assert response.status_code == 404


@pytest.mark.parametrize(
    "params",
    [
        {"card_type": "PREPAID"},
        {"network": "AMEX"},
        {"status": "SUSPENDED"},
    ],
)
def test_payment_scheme_filter_rejects_unsupported_values(client, params):
    response = client.get("/api/v1/schemes", params=params)
    assert response.status_code == 422


def test_payment_scheme_status_filter_and_all_option(client, db_session):
    db_session.add(
        PaymentSchemeDB(
            scheme_id="test_inactive_visa_debit",
            scheme_name="Test Inactive Visa Debit",
            network_code="VISA",
            card_type="DEBIT",
            market_scope="REGIONAL",
            primary_region="SG",
            funding_model="BANK_ACCOUNT",
            supports_domestic=True,
            supports_international=True,
            status="INACTIVE",
            configuration={
                "transaction_types": ["PURCHASE"],
                "notes": "Test-only inactive scheme.",
            },
        )
    )
    db_session.flush()

    default_response = client.get("/api/v1/schemes")
    inactive_response = client.get("/api/v1/schemes", params={"status": "INACTIVE"})
    all_response = client.get("/api/v1/schemes", params={"status": "ALL"})

    assert default_response.status_code == 200
    assert "test_inactive_visa_debit" not in {
        item["scheme_id"] for item in default_response.json()
    }
    assert inactive_response.status_code == 200
    assert [item["scheme_id"] for item in inactive_response.json()] == [
        "test_inactive_visa_debit"
    ]
    assert all_response.status_code == 200
    assert "test_inactive_visa_debit" in {
        item["scheme_id"] for item in all_response.json()
    }


def valid_scheme_payload():
    return {
        "scheme_id": "test_visa_debit",
        "scheme_name": "Test Visa Debit",
        "network_code": "VISA",
        "card_type": "DEBIT",
        "market_scope": "GLOBAL",
        "primary_region": "GLOBAL",
        "funding_model": "BANK_ACCOUNT",
        "supports_domestic": True,
        "supports_international": True,
        "status": "ACTIVE",
        "configuration": {
            "transaction_types": ["PURCHASE", "REFUND"],
            "notes": "Synthetic test profile.",
        },
    }


def test_scheme_response_rejects_funding_model_mismatch():
    payload = valid_scheme_payload()
    payload["funding_model"] = "CREDIT_LINE"
    with pytest.raises(ValidationError, match="funding_model must match card_type"):
        PaymentSchemeResponse.model_validate(payload)


def test_scheme_response_rejects_unsupported_network():
    payload = valid_scheme_payload()
    payload["network_code"] = "AMEX"
    with pytest.raises(ValidationError):
        PaymentSchemeResponse.model_validate(payload)


@pytest.mark.parametrize(
    "transaction_types",
    [
        [],
        ["PURCHASE", "PURCHASE"],
        ["PURCHASE", "CHARGEBACK"],
    ],
)
def test_scheme_response_rejects_invalid_transaction_types(transaction_types):
    payload = valid_scheme_payload()
    payload["configuration"]["transaction_types"] = transaction_types
    with pytest.raises(ValidationError):
        PaymentSchemeResponse.model_validate(payload)


def test_scheme_response_rejects_unknown_configuration_fields():
    payload = valid_scheme_payload()
    payload["configuration"]["unexpected"] = True
    with pytest.raises(ValidationError):
        PaymentSchemeResponse.model_validate(payload)
