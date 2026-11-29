from datetime import datetime, timezone

from app.domain.scenarios import (
    ScenarioAction, ScenarioAssertionDefinition, ScenarioAssertionKind,
    ScenarioDefinition, ScenarioStepDefinition,
)
from app.repositories.postgres_scenario_repository import PostgresScenarioRepository
from app.services.scenario_runner import ScenarioRunner

NOW = datetime(2026, 11, 29, 9, 0, tzinfo=timezone.utc)


def definition():
    return ScenarioDefinition(
        scenario_id="api-replay-scenario", name="Synthetic replay source",
        tags=["synthetic"],
        steps=[ScenarioStepDefinition(step_id="observe", action=ScenarioAction.VERIFY)],
        assertions=[ScenarioAssertionDefinition(
            assertion_id="count", kind=ScenarioAssertionKind.TRANSACTION_COUNT,
            target_step_id="observe", expected=1,
        )],
        created_at=NOW,
    )


def complete_source(client, db_session):
    repository = PostgresScenarioRepository(db_session)
    scenario = definition()
    repository.add_definition(scenario)
    created = client.post("/api/v1/scenarios/api-replay-scenario/versions/1/runs")
    assert created.status_code == 201, created.text
    run_id = created.json()["run"]["run_id"]
    result = ScenarioRunner({ScenarioAction.VERIFY: lambda p, o: {"transaction_count": 1}},
                            clock=lambda: NOW).run(scenario, run_id=run_id)
    body = repository._evidence_json(result.model_dump(mode="python"))
    persisted = client.post(f"/api/v1/scenario-runs/{run_id}/evidence", json=body)
    assert persisted.status_code == 200, persisted.text
    return run_id


def test_replay_request_copies_snapshot_and_records_source_lineage(client, db_session):
    source_id = complete_source(client, db_session)
    source = PostgresScenarioRepository(db_session).get_run(source_id)
    response = client.post(f"/api/v1/scenario-runs/{source_id}/replays")
    assert response.status_code == 201, response.text
    replay = response.json()
    assert replay["run"]["status"] == "pending"
    assert replay["run"]["replay_of_run_id"] == source_id
    assert replay["run"]["run_id"] != source_id
    assert replay["scenario"] == source.scenario.model_dump(mode="json")
    assert replay["snapshot_sha256"] == source.snapshot_sha256
    assert client.get(f"/api/v1/scenario-runs/{replay['run']['run_id']}/report").status_code == 409


def test_replay_request_requires_terminal_evidence(client, db_session):
    scenario = definition()
    repository = PostgresScenarioRepository(db_session)
    repository.add_definition(scenario)
    created = client.post("/api/v1/scenarios/api-replay-scenario/versions/1/runs")
    run_id = created.json()["run"]["run_id"]
    assert client.post(f"/api/v1/scenario-runs/{run_id}/replays").status_code == 409
    missing = "00000000-0000-0000-0000-000000000000"
    assert client.post(f"/api/v1/scenario-runs/{missing}/replays").status_code == 404
