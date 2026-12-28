import re
from uuid import uuid4

from playwright.sync_api import Page, expect

from tests.e2e.pages.cards_page import CardsPage


def test_issue_card_successfully(dashboard_page: Page):
    cardholder_name = f"E2E Test User {uuid4().hex[:8]}"
    cards_page = CardsPage(dashboard_page)
    cards_page.open()
    cards_page.open_issue_card_form()

    expect(
        dashboard_page.locator(
            'input[name="pan"], input[name="cvv"], input[name="cvc"]'
        )
    ).to_have_count(0)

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
    expect(detail_panel.get_by_text(re.compile(r"^\\*{4}-\\*{4}-\\*{4}-\\d{4}$"))).to_be_visible()


def test_card_details_and_status_lifecycle(dashboard_page: Page):
    cardholder_name = f"E2E Lifecycle User {uuid4().hex[:8]}"
    cards_page = CardsPage(dashboard_page)
    cards_page.open()
    cards_page.open_issue_card_form()

    expect(
        dashboard_page.locator(
            'input[name="pan"], input[name="cvv"], input[name="cvc"]'
        )
    ).to_have_count(0)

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
    expect(
        detail_panel.get_by_text(
            re.compile(r"^\\*{4}-\\*{4}-\\*{4}-\\d{4}$")
        )
    ).to_be_visible()

    detail_panel.get_by_role("button", name="Deactivate Card").click()
    expect(detail_panel.get_by_text("INACTIVE", exact=True)).to_be_visible()
    expect(detail_panel.get_by_role("button", name="Activate Card")).to_be_visible()
