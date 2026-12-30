from uuid import uuid4

from httpx import Client

from playwright.sync_api import Page, expect

from tests.e2e.pages.cards_page import CardsPage


def test_issue_card_successfully(dashboard_page: Page):
    cardholder_name = f"E2E Test User {uuid4().hex[:8]}"
    cards_page = CardsPage(dashboard_page)
    cards_page.open()
    cards_page.open_issue_card_form()
    expect(dashboard_page.locator('input[name="pan"], input[name="cvv"], input[name="cvc"]')).to_have_count(0)
    cards_page.fill_card_form(
        cardholder_name=cardholder_name,
        network="VISA",
        initial_balance="1000",
        expiry_date="2030-12-31",
    )
    cards_page.submit_card()
    cards_page.expect_success_message()
    cards_page.expect_cardholder(cardholder_name)

    cards_page.cards_list_panel.get_by_role("button", name="Details").last.click()
    detail_panel = dashboard_page.locator(".card-detail-panel")
    expect(detail_panel.get_by_text("****-****-****-", exact=False)).to_be_visible()


def test_card_details_and_status_lifecycle(dashboard_page: Page):
    cardholder_name = f"E2E Lifecycle User {uuid4().hex[:8]}"
    cards_page = CardsPage(dashboard_page)
    cards_page.open()
    cards_page.open_issue_card_form()
    expect(dashboard_page.locator('input[name="pan"], input[name="cvv"], input[name="cvc"]')).to_have_count(0)
    cards_page.fill_card_form(
        cardholder_name=cardholder_name,
        network="MASTERCARD",
        initial_balance="250",
        expiry_date="2030-12-31",
    )
    cards_page.submit_card()
    cards_page.expect_success_message()
    cards_page.expect_cardholder(cardholder_name)

    cards_page.cards_list_panel.get_by_role("button", name="Details").last.click()
    detail_panel = dashboard_page.locator(".card-detail-panel")
    expect(detail_panel.get_by_role("heading", name="Card Details")).to_be_visible()
    expect(detail_panel.get_by_text(cardholder_name, exact=True)).to_be_visible()
    expect(detail_panel.get_by_text("****-****-****-", exact=False)).to_be_visible()

    detail_panel.get_by_role("button", name="Deactivate Card").click()
    expect(detail_panel.get_by_text("INACTIVE", exact=True)).to_be_visible()
    activate_button = detail_panel.get_by_role("button", name="Activate Card")
    expect(activate_button).to_be_visible()
    activate_button.click()
    expect(detail_panel.get_by_text("ACTIVE", exact=True)).to_be_visible()
    expect(detail_panel.get_by_role("button", name="Deactivate Card")).to_be_visible()

def test_card_details_show_all_transaction_merchant_associations(
        dashboard_page: Page,
        backend_url: str,
        issued_e2e_card: dict,
        authorized_transaction: dict,
):
    """A card can transact with multiple merchants; details show observed history, not ownership."""

    second_merchant_id = "e2e-merchant-002"
    with Client(base_url=backend_url, timeout=10.0) as client:
        response = client.post(
            "/api/v1/transactions/authorize",
            json={
                "card_id": issued_e2e_card["card_id"],
                "amount": 25,
                "merchant_id": second_merchant_id,
            },
        )

    assert response.status_code == 200, response.text

    cards_page = CardsPage(dashboard_page)
    cards_page.open()
    cards_page.cards_list_panel.get_by_role("button", name="Details").last.click()

    detail_panel = dashboard_page.locator(".card-detail-panel")
    activity = detail_panel.get_by_role("region", name="Merchant activity")
    expect(activity).to_be_visible()
    expect(activity.get_by_text("e2e-merchant-001", exact=True)).to_be_visible()
    expect(activity.get_by_text(second_merchant_id, exact=True)).to_be_visible()
    expect(activity.get_by_text("2 merchants", exact=True)).to_be_visible()
    expect(activity.get_by_text("1 transaction", exact=True)).to_have_count(2)
    expect(activity.get_by_text("not permanently assigned to one merchant")).to_be_visible()



def test_card_issue_form_rejects_whitespace_cardholder_name(dashboard_page: Page):
    cards_page = CardsPage(dashboard_page)
    cards_page.open()
    cards_page.open_issue_card_form()
    cards_page.fill_card_form(
        cardholder_name="   ",
        network="VISA",
        initial_balance="100",
        expiry_date="2030-12-31",
    )
    cards_page.submit_card()

    expect(dashboard_page.get_by_text("Cardholder name is required.", exact=True)).to_be_visible()
    expect(cards_page.cards_list_panel.get_by_text("   ", exact=True)).to_have_count(0)
