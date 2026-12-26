from decimal import Decimal

def test_refund_full_amount(client, settled_transaction):
    """Positive case: refund the full settled amount."""
    transaction_id = settled_transaction["transaction_id"]
    settled_amount = 1000

    response = client.post(
        f"/api/v1/transactions/{transaction_id}/refund",
        json={"refund_amount": settled_amount}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["transaction_id"] == transaction_id
    assert data["status"] == "REFUNDED"
    assert Decimal(data["remaining_balance"]) == Decimal("0.00")
    assert "refund_id" in data


def test_refund_partial_amount(client, settled_transaction):
    """Positive case: partially refund a settled transaction."""
    transaction_id = settled_transaction["transaction_id"]
    settled_amount = 1000
    refund_amount = 500

    response = client.post(
        f"/api/v1/transactions/{transaction_id}/refund",
        json={"refund_amount": refund_amount}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "PARTIALLY_REFUNDED"
    assert Decimal(data["remaining_balance"]) == Decimal("500.00")


def test_refund_partial_then_full(client, settled_transaction):
    """Positive case: partial refund followed by refunding the remaining balance."""
    transaction_id = settled_transaction["transaction_id"]
    settled_amount = 1000

    first_response = client.post(
        f"/api/v1/transactions/{transaction_id}/refund",
        json={"refund_amount": 500}
    )

    assert first_response.status_code == 200
    assert first_response.json()["status"] == "PARTIALLY_REFUNDED"
    assert Decimal(first_response.json()["remaining_balance"]) == Decimal("500.00")

    second_response = client.post(
        f"/api/v1/transactions/{transaction_id}/refund",
        json={"refund_amount": 500}
    )

    assert second_response.status_code == 200

    data = second_response.json()

    assert data["status"] == "REFUNDED"
    assert Decimal(data["remaining_balance"]) == Decimal("0.00")


def test_refund_multiple_partial_amounts(client, settled_transaction):
    """Positive case: multiple partial refunds."""
    transaction_id = settled_transaction["transaction_id"]

    first_response = client.post(
        f"/api/v1/transactions/{transaction_id}/refund",
        json={"refund_amount": 250}
    )

    assert first_response.status_code == 200
    assert first_response.json()["status"] == "PARTIALLY_REFUNDED"
    assert Decimal(first_response.json()["remaining_balance"]) == Decimal("750.00")

    second_response = client.post(
        f"/api/v1/transactions/{transaction_id}/refund",
        json={"refund_amount": 250}
    )

    assert second_response.status_code == 200
    assert second_response.json()["status"] == "PARTIALLY_REFUNDED"
    assert Decimal(second_response.json()["remaining_balance"]) == Decimal("500.00")


def test_refund_exceeds_remaining_balance(client, settled_transaction):
    """Negative case: refund amount exceeding remaining balance returns 400."""
    transaction_id = settled_transaction["transaction_id"]

    response = client.post(
        f"/api/v1/transactions/{transaction_id}/refund",
        json={"refund_amount": 1001}
    )

    assert response.status_code == 400
    assert "exceeds" in response.json()["detail"].lower()


def test_refund_not_settled(client, captured_transaction):
    """Negative case: refunding a transaction that has not settled returns 409."""
    response = client.post(
        f"/api/v1/transactions/{captured_transaction['transaction_id']}/refund",
        json={"refund_amount": 100}
    )

    assert response.status_code == 409


def test_refund_already_fully_refunded(client, settled_transaction):
    """Negative case: a fully refunded transaction cannot be refunded again."""
    transaction_id = settled_transaction["transaction_id"]

    first_response = client.post(
        f"/api/v1/transactions/{transaction_id}/refund",
        json={"refund_amount": 1000}
    )

    assert first_response.status_code == 200
    assert first_response.json()["status"] == "REFUNDED"

    second_response = client.post(
        f"/api/v1/transactions/{transaction_id}/refund",
        json={"refund_amount": 1}
    )

    assert second_response.status_code == 409


def test_refund_transaction_not_found(client):
    """Negative case: refunding a non-existent transaction returns 404."""
    response = client.post(
        "/api/v1/transactions/non-existent-id/refund",
        json={"refund_amount": 100}
    )

    assert response.status_code == 404


def test_refund_zero_amount(client, settled_transaction):
    """Boundary case: zero refund is rejected by request validation."""
    response = client.post(
        f"/api/v1/transactions/{settled_transaction['transaction_id']}/refund",
        json={"refund_amount": 0}
    )

    assert response.status_code == 422


def test_refund_negative_amount(client, settled_transaction):
    """Boundary case: negative refund is rejected by request validation."""
    response = client.post(
        f"/api/v1/transactions/{settled_transaction['transaction_id']}/refund",
        json={"refund_amount": -10}
    )

    assert response.status_code == 422

def test_refund_operations_have_unique_ids_and_structured_history(
        client,
        settled_transaction,
):
    """Each refund has its own ID and amount is retained in transaction history."""
    transaction_id = settled_transaction["transaction_id"]
    path = f"/api/v1/transactions/{transaction_id}/refund"

    first = client.post(
        path,
        json={"refund_amount": "125.50"},
        headers={"Idempotency-Key": "refund-history-amount-001"},
    )
    second = client.post(
        path,
        json={"refund_amount": "75.25"},
        headers={"Idempotency-Key": "refund-history-amount-002"},
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["refund_id"] != second.json()["refund_id"]

    transaction = client.get(
        f"/api/v1/transactions/{transaction_id}",
    )
    assert transaction.status_code == 200
    refund_events = [
        event for event in transaction.json()["history"]
        if event["status"] in {"PARTIALLY_REFUNDED", "REFUNDED"}
    ]
    assert [Decimal(str(event["amount"])) for event in refund_events] == [
        Decimal("125.50"),
        Decimal("75.25"),
    ]
