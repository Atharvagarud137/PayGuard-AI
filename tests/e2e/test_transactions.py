from playwright.sync_api import Page, expect

from tests.e2e.pages.transactions_page import TransactionsPage


def test_transactions_page_loads(page: Page):
    """
    Verify that the Transactions page loads successfully
    and displays its core transaction interface.
    """

    page.goto("http://localhost:5173")

    transactions_page = TransactionsPage(page)

    transactions_page.open()

    transactions_page.expect_page_loaded()


def test_transactions_page_shows_empty_state(page: Page):
    """
    Verify that the Transactions page displays the expected
    empty state when no transactions are available.
    """

    page.goto("http://localhost:5173")

    transactions_page = TransactionsPage(page)

    transactions_page.open()

    transactions_page.expect_page_loaded()

    transactions_page.expect_empty_state()


def test_authorized_transaction_appears_in_transactions(
        page: Page,
        authorized_transaction: dict,
):
    """
    Verify that an authorized transaction created through the API
    appears correctly in the Transactions page.
    """

    page.goto("http://localhost:5173")

    transactions_page = TransactionsPage(page)

    transactions_page.open()

    transactions_page.expect_page_loaded()

    transaction_id = authorized_transaction[
        "transaction_id"
    ]

    transactions_page.expect_transaction_visible(
        transaction_id
    )

    transactions_page.expect_merchant_visible(
        "e2e-merchant-001"
    )

    transactions_page.expect_status_visible(
        "AUTHORIZED"
    )


def test_authorized_transaction_lifecycle_can_be_opened(
        page: Page,
        authorized_transaction: dict,
):
    """
    Verify that the lifecycle dialog can be opened for an
    authorized transaction.
    """

    page.goto("http://localhost:5173")

    transactions_page = TransactionsPage(page)

    transactions_page.open()

    transactions_page.expect_page_loaded()

    transaction_id = authorized_transaction[
        "transaction_id"
    ]

    transactions_page.expect_transaction_visible(
        transaction_id
    )

    transactions_page.open_transaction_lifecycle(
        transaction_id
    )

    transactions_page.expect_lifecycle_dialog()

    transactions_page.close_lifecycle()


def test_user_can_authorize_transaction_from_transactions_ui(
        dashboard_page: Page,
        issued_e2e_card: dict,
):
    """
    Verify that a user can authorize a payment from the Transactions UI
    using an active card and inspect the created transaction.
    """

    transactions_page = TransactionsPage(dashboard_page)
    transactions_page.open()
    transactions_page.expect_page_loaded()

    card_select = dashboard_page.get_by_label(
        "Active Card",
        exact=True,
    )
    card_select.select_option(
        issued_e2e_card["card_id"]
    )

    dashboard_page.get_by_label(
        "Amount (USD)",
        exact=True,
    ).fill("125.50")

    dashboard_page.get_by_label(
        "Merchant ID",
        exact=True,
    ).fill("e2e-ui-merchant-001")

    dashboard_page.get_by_role(
        "button",
        name="Authorize Payment",
        exact=True,
    ).click()

    authorization_result = dashboard_page.get_by_role(
        "status"
    )

    expect(
        authorization_result
    ).to_contain_text("Payment authorized")

    expect(
        transactions_page.lifecycle_dialog
    ).to_be_visible()

    expect(
        transactions_page.lifecycle_dialog
    ).to_contain_text("AUTHORIZED")

    expect(
        transactions_page.lifecycle_dialog
    ).to_contain_text("e2e-ui-merchant-001")


def test_user_can_capture_and_settle_transaction_from_ui(
        dashboard_page: Page,
        authorized_transaction: dict,
):
    """
    Verify the transaction lifecycle can move from AUTHORIZED
    through CAPTURED to SETTLED using the dashboard controls.
    """

    transactions_page = TransactionsPage(dashboard_page)
    transactions_page.open()
    transactions_page.expect_page_loaded()

    transaction_id = authorized_transaction["transaction_id"]
    transactions_page.open_transaction_lifecycle(transaction_id)
    transactions_page.expect_lifecycle_dialog()

    dashboard_page.get_by_label(
        "Total Capture Amount (USD)",
        exact=True,
    ).fill("75.25")

    dashboard_page.get_by_label(
        "Number of Captures", exact=True,
    ).fill("1")
    dashboard_page.get_by_role(
        "button", name="Review Captures", exact=True,
    ).click()
    dashboard_page.get_by_role(
        "button", name="Confirm and Process", exact=True,
    ).click()

    dialog = transactions_page.lifecycle_dialog
    expect(dialog).to_contain_text("CAPTURED")
    expect(dialog).to_contain_text("$75.25")

    dashboard_page.get_by_role(
        "button",
        name="Settle Transaction",
        exact=True,
    ).click()

    expect(dialog).to_contain_text("SETTLED")
    expect(dialog).to_contain_text("$75.25")



def test_user_can_partially_and_fully_refund_settled_transaction_from_ui(
        dashboard_page: Page,
        authorized_transaction: dict,
):
    """Verify partial and remaining-balance refunds from the lifecycle UI."""

    transactions_page = TransactionsPage(dashboard_page)
    transactions_page.open()
    transactions_page.expect_page_loaded()

    transaction_id = authorized_transaction["transaction_id"]
    transactions_page.open_transaction_lifecycle(transaction_id)
    transactions_page.expect_lifecycle_dialog()

    dashboard_page.get_by_label(
        "Total Capture Amount (USD)", exact=True,
    ).fill("75.25")
    dashboard_page.get_by_label(
        "Number of Captures", exact=True,
    ).fill("1")
    dashboard_page.get_by_role(
        "button", name="Review Captures", exact=True,
    ).click()
    dashboard_page.get_by_role(
        "button", name="Confirm and Process", exact=True,
    ).click()

    dialog = transactions_page.lifecycle_dialog
    expect(dialog).to_contain_text("CAPTURED")

    dashboard_page.get_by_role(
        "button", name="Settle Transaction", exact=True,
    ).click()
    expect(dialog).to_contain_text("SETTLED")

    dashboard_page.get_by_label(
        "Amount Per Refund (USD)", exact=True,
    ).fill("12.50")
    dashboard_page.get_by_label(
        "Number of Refunds", exact=True,
    ).fill("2")
    dashboard_page.get_by_role(
        "button", name="Review Refunds", exact=True,
    ).click()
    expect(dialog).to_contain_text("Refund 1: $12.50")
    expect(dialog).to_contain_text("Refund 2: $12.50")
    dashboard_page.get_by_role(
        "button", name="Confirm and Process", exact=True,
    ).click()

    expect(dialog).to_contain_text("$25.00")
    expect(dialog).to_contain_text(
        "Refund plan completed: 2 operations totalling $25.00."
    )

    dashboard_page.get_by_label(
        "Amount Per Refund (USD)", exact=True,
    ).fill("50.25")
    dashboard_page.get_by_label(
        "Number of Refunds", exact=True,
    ).fill("1")
    dashboard_page.get_by_role(
        "button", name="Review Refunds", exact=True,
    ).click()
    dashboard_page.get_by_role(
        "button", name="Confirm and Process", exact=True,
    ).click()

    expect(dialog).to_contain_text("REFUNDED")
    expect(dialog).to_contain_text("$75.25")
    expect(dialog.get_by_label("Amount Per Refund (USD)", exact=True)).to_have_count(0)



def test_user_can_split_total_capture_into_multiple_operations(
        dashboard_page: Page,
        authorized_transaction: dict,
):
    """Verify the total capture is split into the requested operations."""

    transactions_page = TransactionsPage(dashboard_page)
    transactions_page.open()
    transactions_page.expect_page_loaded()
    transactions_page.open_transaction_lifecycle(
        authorized_transaction["transaction_id"]
    )
    transactions_page.expect_lifecycle_dialog()

    dashboard_page.get_by_label(
        "Total Capture Amount (USD)", exact=True,
    ).fill("75.25")
    dashboard_page.get_by_label(
        "Number of Captures", exact=True,
    ).fill("2")
    dashboard_page.get_by_role(
        "button", name="Review Captures", exact=True,
    ).click()

    dialog = transactions_page.lifecycle_dialog
    expect(dialog).to_contain_text("Capture 1: $37.63")
    expect(dialog).to_contain_text("Capture 2: $37.62")

    dashboard_page.get_by_role(
        "button", name="Confirm and Process", exact=True,
    ).click()
    expect(dialog).to_contain_text("CAPTURED")
    expect(dialog).to_contain_text("$75.25")

    dashboard_page.get_by_role(
        "button", name="Settle Transaction", exact=True,
    ).click()
    expect(dialog).to_contain_text("SETTLED")
    expect(dialog).to_contain_text("$75.25")
