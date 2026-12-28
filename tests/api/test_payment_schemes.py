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


def test_payment_scheme_detail_returns_configuration(client):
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


def test_payment_scheme_filter_rejects_invalid_card_type(client):
    response = client.get("/api/v1/schemes", params={"card_type": "PREPAID"})
    assert response.status_code == 422
