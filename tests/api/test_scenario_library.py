from datetime import datetime, timezone

from app.domain.scenarios import (ScenarioAction, ScenarioAssertionDefinition, ScenarioAssertionKind, ScenarioDefinition, ScenarioStepDefinition)
from app.repositories.postgres_scenario_repository import PostgresScenarioRepository


def _definition():
    return ScenarioDefinition(
        scenario_id="library-example", name="Library example", version=1,
        description="Synthetic library fixture", tags=["synthetic", "library"],
        steps=[ScenarioStepDefinition(step_id="inspect", action=ScenarioAction.VERIFY)],
        assertions=[ScenarioAssertionDefinition(assertion_id="audit-check", kind=ScenarioAssertionKind.AUDIT_INTEGRITY, expected=True)], created_at=datetime(2026, 12, 20, tzinfo=timezone.utc),
    )


def test_scenario_library_lists_distinct_scenarios_and_versions(client, db_session):
    repository = PostgresScenarioRepository(db_session)
    repository.add_definition(_definition())
    repository.add_definition(_definition().model_copy(update={"version": 2}))
    db_session.commit()

    response = client.get("/api/v1/scenarios")
    assert response.status_code == 200
    assert response.json() == [{
        "scenario_id": "library-example", "name": "Library example",
        "description": "Synthetic library fixture", "tags": ["synthetic", "library"],
        "versions": [2, 1],
    }]

    versions = client.get("/api/v1/scenarios/library-example/versions")
    assert versions.status_code == 200
    assert [item["version"] for item in versions.json()] == [1, 2]


def test_scenario_library_missing_versions_returns_404(client):
    response = client.get("/api/v1/scenarios/not-present/versions")
    assert response.status_code == 404
