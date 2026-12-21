from app.domain.scenarios import ScenarioRunStatus


def test_sample_merchant_scenario_executes_and_persists_evidence(client, db_session):
    response = client.post("/api/v1/sample-merchant/scenario-runs")
    assert response.status_code == 201
    payload = response.json()
    assert payload["status"] == ScenarioRunStatus.PASSED.value
    assert payload["step_results"][0]["status"] == "passed"
    assert payload["assertion_results"][0]["status"] == "passed"

    evidence = client.get(f"/api/v1/scenario-runs/{payload['run_id']}/evidence")
    assert evidence.status_code == 200
    assert evidence.json()["run"]["status"] == "passed"
    timeline = client.get(f"/api/v1/scenario-runs/{payload['run_id']}/timeline")
    assert timeline.status_code == 200
    assert [event["sequence"] for event in timeline.json()] == list(range(1, len(timeline.json()) + 1))


def test_sample_merchant_replay_uses_frozen_snapshot(client):
    first = client.post("/api/v1/sample-merchant/scenario-runs")
    assert first.status_code == 201
    replay = client.post(f"/api/v1/sample-merchant/scenario-runs/{first.json()['run_id']}/replay")
    assert replay.status_code == 201
    assert replay.json()["status"] == "passed"
    assert replay.json()["replay_of_run_id"] == first.json()["run_id"]


def test_sample_merchant_replay_rejects_unknown_run(client):
    from uuid import uuid4
    response = client.post(f"/api/v1/sample-merchant/scenario-runs/{uuid4()}/replay")
    assert response.status_code == 404
