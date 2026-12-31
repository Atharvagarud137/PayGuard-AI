from playwright.sync_api import Page, expect


def test_payment_scheme_catalogue_filters_and_details(dashboard_page: Page):
    dashboard_page.get_by_role("button", name="Payment Schemes", exact=True).click()

    expect(
        dashboard_page.get_by_role("heading", name="Payment Scheme Catalogue", exact=True)
    ).to_be_visible()
    expect(dashboard_page.get_by_text("6 configured schemes", exact=True)).to_be_visible()
    expect(dashboard_page.get_by_text("Synthetic demo", exact=True)).to_have_count(2)
    expect(dashboard_page.get_by_text("API: same-origin proxy", exact=True)).to_be_visible()
    expect(dashboard_page.get_by_text("6 results", exact=True)).to_be_visible()

    for name in (
        "Visa Debit",
        "Visa Credit",
        "Mastercard Debit",
        "Mastercard Credit",
        "RuPay Debit",
        "RuPay Credit",
    ):
        expect(dashboard_page.get_by_role("heading", name=name, exact=True)).to_be_visible()

    card_type = dashboard_page.get_by_label("Card type")
    network = dashboard_page.get_by_label("Network")

    card_type.select_option("DEBIT")
    expect(dashboard_page.get_by_text("3 results", exact=True)).to_be_visible()
    expect(dashboard_page.get_by_role("heading", name="Visa Credit", exact=True)).to_have_count(0)
    expect(dashboard_page.get_by_role("heading", name="RuPay Debit", exact=True)).to_be_visible()

    card_type.select_option("CREDIT")
    expect(dashboard_page.get_by_text("3 results", exact=True)).to_be_visible()
    expect(dashboard_page.get_by_role("heading", name="Visa Debit", exact=True)).to_have_count(0)

    card_type.select_option("ALL")
    network.select_option("VISA")
    expect(dashboard_page.get_by_text("2 results", exact=True)).to_be_visible()
    expect(dashboard_page.get_by_role("heading", name="Visa Debit", exact=True)).to_be_visible()
    expect(dashboard_page.get_by_role("heading", name="Visa Credit", exact=True)).to_be_visible()
    expect(dashboard_page.get_by_role("heading", name="RuPay Debit", exact=True)).to_have_count(0)

    network.select_option("MASTERCARD")
    expect(dashboard_page.get_by_text("2 results", exact=True)).to_be_visible()
    expect(dashboard_page.get_by_role("heading", name="Mastercard Debit", exact=True)).to_be_visible()
    expect(dashboard_page.get_by_role("heading", name="Mastercard Credit", exact=True)).to_be_visible()

    network.select_option("RUPAY")
    expect(dashboard_page.get_by_text("2 results", exact=True)).to_be_visible()
    expect(dashboard_page.get_by_role("heading", name="RuPay Debit", exact=True)).to_be_visible()
    expect(dashboard_page.get_by_role("heading", name="RuPay Credit", exact=True)).to_be_visible()

    card_type.select_option("CREDIT")
    expect(dashboard_page.get_by_text("1 result", exact=True)).to_be_visible()
    expect(dashboard_page.get_by_role("heading", name="RuPay Credit", exact=True)).to_be_visible()
    expect(dashboard_page.get_by_role("heading", name="RuPay Debit", exact=True)).to_have_count(0)

    dashboard_page.get_by_role("button", name="View configuration", exact=False).click()
    detail = dashboard_page.locator(".scheme-detail-panel")
    expect(detail.get_by_role("heading", name="RuPay Credit", exact=True)).to_be_visible()
    expect(detail.get_by_text("DOMESTIC", exact=True)).to_be_visible()
    expect(detail.get_by_text("CREDIT_LINE", exact=True)).to_be_visible()
    expect(detail.get_by_text("AUTHORIZATION_HOLD", exact=True)).to_be_visible()
    expect(detail.get_by_text("Read-only synthetic scheme configuration.", exact=True)).to_be_visible()

    detail.get_by_role("button", name="Close", exact=True).click()
    expect(detail).to_have_count(0)
