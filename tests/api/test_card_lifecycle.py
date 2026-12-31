from datetime import date, timedelta

from app.database_models import CardDB
from app.models import CardStatus


def test_list_cards_returns_issued_cards(client, issued_card):
    response = client.get("/api/v1/cards")
    assert response.status_code == 200
    assert any(item["card_id"] == issued_card["card_id"] for item in response.json())


def test_get_card_details(client, issued_card):
    response = client.get(f"/api/v1/cards/{issued_card['card_id']}")
    assert response.status_code == 200
    assert response.json()["card_id"] == issued_card["card_id"]
    assert response.json()["card_number"].startswith("****-****-****-")


def test_get_missing_card_returns_404(client):
    response = client.get("/api/v1/cards/missing-card")
    assert response.status_code == 404


def test_card_status_can_be_deactivated_and_reactivated(client, issued_card):
    card_id = issued_card["card_id"]
    inactive = client.patch(f"/api/v1/cards/{card_id}/status", json={"status": "INACTIVE"})
    assert inactive.status_code == 200
    assert inactive.json()["status"] == "INACTIVE"

    active = client.patch(f"/api/v1/cards/{card_id}/status", json={"status": "ACTIVE"})
    assert active.status_code == 200
    assert active.json()["status"] == "ACTIVE"


def test_card_status_endpoint_rejects_manual_expired_status(client, issued_card):
    response = client.patch(
        f"/api/v1/cards/{issued_card['card_id']}/status",
        json={"status": "EXPIRED"},
    )
    assert response.status_code == 422


def test_expired_card_cannot_be_reactivated(client, issued_card, db_session):
    card = db_session.get(CardDB, issued_card["card_id"])
    assert card is not None
    card.expiry_date = (date.today() - timedelta(days=1)).isoformat()
    db_session.flush()

    response = client.patch(
        f"/api/v1/cards/{issued_card['card_id']}/status",
        json={"status": "ACTIVE"},
    )
    assert response.status_code == 409


def test_legacy_expiry_format_cannot_be_reactivated(client, issued_card, db_session):
    card = db_session.get(CardDB, issued_card["card_id"])
    assert card is not None
    card.expiry_date = "01/2020"
    db_session.flush()

    response = client.patch(
        f"/api/v1/cards/{issued_card['card_id']}/status",
        json={"status": "ACTIVE"},
    )
    assert response.status_code == 409


def test_list_cards_derives_expired_status_for_past_expiry(client, issued_card, db_session):
    card = db_session.get(CardDB, issued_card["card_id"])
    assert card is not None
    card.expiry_date = (date.today() - timedelta(days=1)).isoformat()
    db_session.flush()

    response = client.get("/api/v1/cards")

    assert response.status_code == 200
    listed_card = next(item for item in response.json() if item["card_id"] == issued_card["card_id"])
    assert listed_card["status"] == "EXPIRED"


def test_get_card_derives_expired_status_without_persisting_read_side_effect(
        client, issued_card, db_session):
    card = db_session.get(CardDB, issued_card["card_id"])
    assert card is not None
    card.expiry_date = (date.today() - timedelta(days=1)).isoformat()
    card.status = CardStatus.INACTIVE
    db_session.flush()

    response = client.get(f"/api/v1/cards/{issued_card['card_id']}")

    assert response.status_code == 200
    assert response.json()["status"] == "EXPIRED"
    db_session.refresh(card)
    assert card.status == CardStatus.INACTIVE


def test_list_cards_derives_expired_status_without_persisting_stored_status(
        client, issued_card, db_session):
    card = db_session.get(CardDB, issued_card["card_id"])
    assert card is not None
    card.expiry_date = (date.today() - timedelta(days=1)).isoformat()
    card.status = CardStatus.INACTIVE
    db_session.flush()

    response = client.get("/api/v1/cards")

    assert response.status_code == 200
    listed_card = next(item for item in response.json() if item["card_id"] == issued_card["card_id"])
    assert listed_card["status"] == "EXPIRED"
    db_session.refresh(card)
    assert card.status == CardStatus.INACTIVE


def test_card_expiring_today_remains_valid_in_list_and_detail(client, issued_card, db_session):
    card = db_session.get(CardDB, issued_card["card_id"])
    assert card is not None
    card.expiry_date = date.today().isoformat()
    db_session.flush()

    list_response = client.get("/api/v1/cards")
    detail_response = client.get(f"/api/v1/cards/{issued_card['card_id']}")

    assert list_response.status_code == 200
    listed_card = next(item for item in list_response.json() if item["card_id"] == issued_card["card_id"])
    assert listed_card["status"] == "ACTIVE"
    assert detail_response.status_code == 200
    assert detail_response.json()["status"] == "ACTIVE"
