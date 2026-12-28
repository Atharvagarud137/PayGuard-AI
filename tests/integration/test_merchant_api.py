from uuid import uuid4

import pytest


def merchant_payload(**overrides):
    payload = {
        "merchant_id": f"mrc_api_{uuid4().hex}",
        "name": "API Test Merchant",
        "status": "ACTIVE",
    }
    payload.update(overrides)
    return payload


def test_create_and_list_merchants(client):
    payload = merchant_payload()
    response = client.post("/api/v1/merchants", json=payload)

    assert response.status_code == 201
    created = response.json()
    assert created["merchant_id"] == payload["merchant_id"]
    assert created["name"] == payload["name"]
    assert created["status"] == "ACTIVE"

    listed = client.get("/api/v1/merchants")
    assert listed.status_code == 200
    assert any(item["merchant_id"] == payload["merchant_id"] for item in listed.json())


def test_get_merchant_by_id(client):
    payload = merchant_payload()
    client.post("/api/v1/merchants", json=payload)

    response = client.get(f"/api/v1/merchants/{payload['merchant_id']}")
    assert response.status_code == 200
    assert response.json()["name"] == payload["name"]


def test_update_merchant_name_and_status(client):
    payload = merchant_payload()
    created = client.post("/api/v1/merchants", json=payload).json()

    response = client.patch(
        f"/api/v1/merchants/{payload['merchant_id']}",
        json={"name": " Updated Store ", "status": "SUSPENDED"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Store"
    assert response.json()["status"] == "SUSPENDED"
    assert response.json()["created_at"] == created["created_at"]
    assert response.json()["updated_at"] >= created["updated_at"]


def test_duplicate_merchant_id_returns_conflict(client):
    payload = merchant_payload()
    assert client.post("/api/v1/merchants", json=payload).status_code == 201
    response = client.post("/api/v1/merchants", json=payload)
    assert response.status_code == 409


@pytest.mark.parametrize(
    "payload",
    [
        {"merchant_id": " ", "name": "Valid"},
        {"merchant_id": "valid", "name": "  "},
        {"merchant_id": "valid", "name": "Valid", "status": "UNKNOWN"},
        {"merchant_id": "valid", "name": "Valid", "unexpected": "field"},
    ],
)
def test_invalid_create_payload_returns_422(client, payload):
    response = client.post("/api/v1/merchants", json=payload)
    assert response.status_code == 422


def test_update_missing_merchant_returns_not_found(client):
    response = client.patch(
        f"/api/v1/merchants/mrc_missing_{uuid4().hex}",
        json={"name": "Does not exist"},
    )
    assert response.status_code == 404


def test_update_rejects_empty_patch(client):
    payload = merchant_payload()
    client.post("/api/v1/merchants", json=payload)
    response = client.patch(
        f"/api/v1/merchants/{payload['merchant_id']}",
        json={},
    )
    assert response.status_code == 422



def test_update_rejects_null_fields(client):
    payload = merchant_payload()
    client.post("/api/v1/merchants", json=payload)
    response = client.patch(
        f"/api/v1/merchants/{payload['merchant_id']}",
        json={"name": None},
    )
    assert response.status_code == 422


def test_get_missing_merchant_returns_not_found(client):
    response = client.get(f"/api/v1/merchants/mrc_missing_{uuid4().hex}")
    assert response.status_code == 404


def test_merchant_search_and_status_filter(client):
    active = merchant_payload(name="Northwind Market", status="ACTIVE")
    suspended = merchant_payload(name="Northwind Outlet", status="SUSPENDED")
    other = merchant_payload(name="Southwind Market", status="ACTIVE")
    for payload in (active, suspended, other):
        assert client.post("/api/v1/merchants", json=payload).status_code == 201

    searched = client.get("/api/v1/merchants", params={"q": "northwind"})
    assert searched.status_code == 200
    assert {item["merchant_id"] for item in searched.json()} == {
        active["merchant_id"], suspended["merchant_id"]
    }

    filtered = client.get("/api/v1/merchants", params={"status": "ACTIVE"})
    assert filtered.status_code == 200
    assert active["merchant_id"] in {item["merchant_id"] for item in filtered.json()}
    assert suspended["merchant_id"] not in {item["merchant_id"] for item in filtered.json()}


def test_merchant_search_matches_identifier(client):
    payload = merchant_payload()
    assert client.post("/api/v1/merchants", json=payload).status_code == 201
    response = client.get("/api/v1/merchants", params={"q": payload["merchant_id"][-8:]})
    assert response.status_code == 200
    assert any(item["merchant_id"] == payload["merchant_id"] for item in response.json())
