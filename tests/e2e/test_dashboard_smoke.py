from playwright.sync_api import Page, expect


def test_dashboard_loads(
        dashboard_page: Page,
):
    """
    Verify that the PayGuard dashboard loads successfully
    and displays its core operational information.
    """

    expect(
        dashboard_page.get_by_role(
            "heading",
            name="Overview",
            exact=True,
        )
    ).to_be_visible()

    expect(
        dashboard_page.get_by_text(
            "Monitor payment activity and gateway health.",
            exact=True,
        )
    ).to_be_visible()

    system_health = dashboard_page.get_by_test_id(
        "system-health"
    )

    expect(
        system_health
    ).to_be_visible()

    gateway_health = dashboard_page.get_by_test_id(
        "health-payment-gateway"
    )

    expect(
        gateway_health
    ).to_be_visible()

    expect(
        gateway_health.get_by_text(
            "Payment Gateway",
            exact=True,
        )
    ).to_be_visible()

    expect(
        dashboard_page.get_by_test_id(
            "health-payment-gateway-state"
        )
    ).to_have_text(
        "Operational"
    )

def test_dashboard_shows_scenario_run_overview(dashboard_page: Page):
    expect(dashboard_page.get_by_role("heading", name="Scenario runs", exact=True)).to_be_visible()
    expect(dashboard_page.get_by_test_id("scenario-run-overview")).to_be_visible()


def test_scenario_library_navigation_and_empty_state(dashboard_page: Page):
    scenarios = dashboard_page.get_by_role("button", name="Scenarios", exact=True)
    expect(scenarios).to_be_visible()
    scenarios.click()

    expect(dashboard_page.get_by_role("heading", name="Scenario library", exact=True)).to_be_visible()
    expect(dashboard_page.get_by_label("Search scenarios")).to_be_visible()
    expect(dashboard_page.get_by_text("No saved scenarios yet.", exact=True)).to_be_visible()


def test_sample_merchant_run_and_evidence_flow(dashboard_page: Page):
    dashboard_page.get_by_role("button", name="Scenario Runs", exact=True).click()
    expect(dashboard_page.get_by_role("heading", name="Scenario runs", exact=True)).to_be_visible()
    dashboard_page.get_by_role("button", name="Run sample merchant", exact=True).click()
    expect(dashboard_page.get_by_text("Sample merchant happy path", exact=True)).to_be_visible()
    dashboard_page.get_by_role("button", name="Inspect evidence", exact=True).first.click()
    expect(dashboard_page.get_by_role("heading", name="Ordered timeline", exact=True)).to_be_visible()
    expect(dashboard_page.get_by_text("request-accepted · passed", exact=True)).to_be_visible()
    dashboard_page.get_by_label("Search runs").fill("Sample merchant")
    expect(dashboard_page.get_by_text("Sample merchant happy path", exact=True)).to_be_visible()
    dashboard_page.get_by_label("Filter runs by status").select_option("passed")
    expect(dashboard_page.get_by_text("Sample merchant happy path", exact=True)).to_be_visible()
    dashboard_page.get_by_label("Search runs").fill("does-not-exist")
    expect(dashboard_page.get_by_text("No runs match these filters.", exact=True)).to_be_visible()\n    dashboard_page.get_by_label("Search runs").fill("Sample merchant")\n    expect(dashboard_page.get_by_text("Sample merchant happy path", exact=True)).to_be_visible()\n    dashboard_page.get_by_label("Filter runs by status").select_option("passed")\n    expect(dashboard_page.get_by_text("Sample merchant happy path", exact=True)).to_be_visible()\n    dashboard_page.get_by_label("Search runs").fill("does-not-exist")\n    expect(dashboard_page.get_by_text("No runs match these filters.", exact=True)).to_be_visible()
