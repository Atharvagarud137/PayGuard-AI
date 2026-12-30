def test_issue_card_success(client):
    """Positive case: valid card creation should succeed."""
    response = client.post("/api/v1/cards", json={
        "cardholder_name": "Atharva Garud",
        "network": "VISA",
        "initial_balance": 5000,
        "expiry_date": "2028-12-31"
    })

    assert response.status_code == 201
    data = response.json()
    assert data["cardholder_name"] == "Atharva Garud"
    assert data["network"] == "VISA"
    assert data["balance"] == 5000
    assert data["status"] == "ACTIVE"
    assert "card_id" in data
    assert data["card_number"].startswith("****-****-****-")


def test_issue_card_missing_required_field(client):
    """Negative case: missing cardholder_name should be rejected."""
    response = client.post("/api/v1/cards", json={
        "network": "VISA",
        "initial_balance": 5000,
        "expiry_date": "2028-12-31"
    })

    assert response.status_code == 422


def test_issue_card_invalid_network(client):
    """Negative case: invalid network type should be rejected."""
    response = client.post("/api/v1/cards", json={
        "cardholder_name": "Atharva Garud",
        "network": "AMEX",
        "initial_balance": 5000,
        "expiry_date": "2028-12-31"
    })

    assert response.status_code == 422


def test_issue_card_zero_initial_balance(client):
    """Boundary case: initial balance of zero should be rejected (must be > 0)."""
    response = client.post("/api/v1/cards", json={
        "cardholder_name": "Atharva Garud",
        "network": "VISA",
        "initial_balance": 0,
        "expiry_date": "2028-12-31"
    })

    assert response.status_code == 422


def test_issue_card_negative_initial_balance(client):
    """Boundary case: negative initial balance should be rejected."""
    response = client.post("/api/v1/cards", json={
        "cardholder_name": "Atharva Garud",
        "network": "VISA",
        "initial_balance": -100,
        "expiry_date": "2028-12-31"
    })

    assert response.status_code == 422


def test_issue_multiple_cards_have_unique_ids(client):
    """Ensures each issued card gets a unique card_id."""
    response1 = client.post("/api/v1/cards", json={
        "cardholder_name": "User One",
        "network": "MASTERCARD",
        "initial_balance": 1000,
        "expiry_date": "2027-01-31"
    })
    response2 = client.post("/api/v1/cards", json={
        "cardholder_name": "User Two",
        "network": "MASTERCARD",
        "initial_balance": 1000,
        "expiry_date": "2027-01-31"
    })

    assert response1.json()["card_id"] != response2.json()["card_id"]


def test_issue_card_rejects_malformed_expiry_date(client):
    response = client.post("/api/v1/cards", json={
        "cardholder_name": "Expiry Test User",
        "network": "VISA",
        "initial_balance": 100,
        "expiry_date": "12/30",
    })
    assert response.status_code == 422


def test_issue_card_rejects_expired_date(client):
    response = client.post("/api/v1/cards", json={
        "cardholder_name": "Expiry Test User",
        "network": "VISA",
        "initial_balance": 100,
        "expiry_date": "2020-01-31",
    })
    assert response.status_code == 422


def test_issue_card_trims_cardholder_name(client):
    response = client.post("/api/v1/cards", json={
        "cardholder_name": "  Demo Cardholder  ",
        "network": "VISA",
        "initial_balance": 100.25,
        "expiry_date": "2028-12-31",
    })

    assert response.status_code == 201
    assert response.json()["cardholder_name"] == "Demo Cardholder"


def test_issue_card_rejects_blank_cardholder_name(client):
    response = client.post("/api/v1/cards", json={
        "cardholder_name": "   ",
        "network": "VISA",
        "initial_balance": 100,
        "expiry_date": "2028-12-31",
    })

    assert response.status_code == 422


def test_issue_card_rejects_cardholder_name_over_255_characters(client):
    response = client.post("/api/v1/cards", json={
        "cardholder_name": "A" * 256,
        "network": "VISA",
        "initial_balance": 100,
        "expiry_date": "2028-12-31",
    })

    assert response.status_code == 422


def test_issue_card_rejects_noncanonical_iso_expiry_dates(client):
    for expiry_date in (
        "20281231",
        "2028-W52-7",
        "2028-2-3",
        " 2028-12-31 ",
    ):
        response = client.post("/api/v1/cards", json={
            "cardholder_name": "Expiry Format Test",
            "network": "VISA",
            "initial_balance": 100,
            "expiry_date": expiry_date,
        })
        assert response.status_code == 422, expiry_date


def test_issue_card_rejects_impossible_calendar_date(client):
    response = client.post("/api/v1/cards", json={
        "cardholder_name": "Invalid Calendar Date",
        "network": "VISA",
        "initial_balance": 100,
        "expiry_date": "2028-02-30",
    })

    assert response.status_code == 422


def test_issue_card_rejects_balance_with_more_than_two_decimal_places(client):
    response = client.post("/api/v1/cards", json={
        "cardholder_name": "Precision Test",
        "network": "VISA",
        "initial_balance": 100.001,
        "expiry_date": "2028-12-31",
    })

    assert response.status_code == 422


def test_issue_card_rejects_pan_and_cvv_input_fields(client):
    response = client.post("/api/v1/cards", json={
        "cardholder_name": "Synthetic Only",
        "network": "VISA",
        "initial_balance": 100,
        "expiry_date": "2028-12-31",
        "pan": "4111111111111111",
        "cvv": "123",
    })

    assert response.status_code == 422
    assert "4111111111111111" not in response.text
    assert "123" not in response.text
