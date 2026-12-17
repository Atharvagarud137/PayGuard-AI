from fastapi.testclient import TestClient


def test_dashboard_card_list_reads_from_postgres(
        client: TestClient,
        issued_card: dict,
) -> None:
    response = client.get("/api/v1/cards")

    assert response.status_code == 200

    cards = response.json()
    matching_cards = [
        card
        for card in cards
        if card["card_id"] == issued_card["card_id"]
    ]

    assert len(matching_cards) == 1
    assert matching_cards[0]["card_number"].startswith("****")


def test_dashboard_transaction_list_reads_from_postgres(
        client: TestClient,
        authorized_transaction: dict,
) -> None:
    response = client.get("/api/v1/transactions")

    assert response.status_code == 200

    transactions = response.json()
    matching_transactions = [
        transaction
        for transaction in transactions
        if transaction["transaction_id"]
        == authorized_transaction["transaction_id"]
    ]

    assert len(matching_transactions) == 1
    assert matching_transactions[0]["status"] == "AUTHORIZED"
    assert matching_transactions[0]["history"]


def test_dashboard_summary_counts_postgres_transactions(
        client: TestClient,
        captured_transaction: dict,
) -> None:
    response = client.get("/api/v1/dashboard/summary")

    assert response.status_code == 200

    summary = response.json()

    assert captured_transaction["status"] == "CAPTURED"
    assert summary == {
        "total_transactions": 1,
        "successful": 0,
        "pending": 1,
        "declined": 0,
        "success_rate": 0.0,
    }


def test_dashboard_scenario_run_overview_reads_persisted_run_and_evidence(client, db_session):
    from datetime import datetime, timezone
    from app.domain.scenarios import ScenarioAction, ScenarioAssertionDefinition, ScenarioAssertionKind, ScenarioDefinition, ScenarioStepDefinition
    from app.repositories.postgres_scenario_repository import PostgresScenarioRepository
    from app.services.scenario_runner import ScenarioRunner

    now = datetime(2026, 12, 17, 5, 0, tzinfo=timezone.utc)
    definition = ScenarioDefinition(
        scenario_id="dashboard-run-overview", name="Synthetic dashboard overview",
        tags=["synthetic"],
        steps=[ScenarioStepDefinition(step_id="observe", action=ScenarioAction.VERIFY)],
        assertions=[ScenarioAssertionDefinition(assertion_id="count", kind=ScenarioAssertionKind.TRANSACTION_COUNT, expected=1)],
        created_at=now,
    )
    repository = PostgresScenarioRepository(db_session)
    repository.add_definition(definition)
    created = client.post("/api/v1/scenarios/dashboard-run-overview/versions/1/runs")
    assert created.status_code == 201, created.text
    run_id = created.json()["run"]["run_id"]

    def failing_handler(parameters, outputs):
        raise RuntimeError("synthetic handler details must not be exposed")

    result = ScenarioRunner({ScenarioAction.VERIFY: failing_handler}, clock=lambda: now).run(definition, run_id=run_id)
    evidence_body = repository._evidence_json(result.model_dump(mode="python"))
    saved = client.post(f"/api/v1/scenario-runs/{run_id}/evidence", json=evidence_body)
    assert saved.status_code == 200, saved.text

    response = client.get("/api/v1/dashboard/scenario-runs")
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["total_runs"] == 1
    assert payload["status_counts"] == {"failed": 1}
    recent = payload["recent_runs"][0]
    assert recent["run_id"] == run_id
    assert recent["scenario_name"] == "Synthetic dashboard overview"
    assert recent["status"] == "failed"
    assert recent["failure_classification"] == "step_execution_failure"
    assert recent["failed_steps"] == 1
    assert recent["report_available"] is True
    assert "synthetic handler details" not in str(payload)
