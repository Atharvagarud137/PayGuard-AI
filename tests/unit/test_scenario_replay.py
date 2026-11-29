from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from app.domain.scenarios import (
    ScenarioAction, ScenarioAssertionDefinition, ScenarioAssertionKind,
    ScenarioDefinition, ScenarioRun, ScenarioRunRecord, ScenarioRunStatus,
    ScenarioStepDefinition,
)
from app.repositories.postgres_scenario_repository import payload_sha256, scenario_payload
from app.services.scenario_replay import replay_scenario
from app.services.scenario_runner import ScenarioRunner

NOW = datetime(2026, 11, 29, 9, 0, tzinfo=timezone.utc)


def sample_definition():
    return ScenarioDefinition(
        scenario_id="replay-scenario", name="Synthetic deterministic replay",
        tags=["synthetic", "replay"],
        steps=[
            ScenarioStepDefinition(step_id="observe", action=ScenarioAction.VERIFY,
                                  parameters={"amount": Decimal("10.00")}),
            ScenarioStepDefinition(step_id="confirm", action=ScenarioAction.RETRY,
                                  depends_on=["observe"]),
        ],
        assertions=[
            ScenarioAssertionDefinition(assertion_id="count",
                                       kind=ScenarioAssertionKind.TRANSACTION_COUNT,
                                       target_step_id="observe", expected=1),
        ],
        created_at=NOW,
    )


def handlers():
    return {
        ScenarioAction.VERIFY: lambda p, o: {"transaction_count": 1, "value": p["amount"]},
        ScenarioAction.RETRY: lambda p, o: {"confirmed_value": o["observe"]["value"]},
    }


def replay_record(scenario, source_id):
    payload = scenario_payload(scenario)
    return ScenarioRunRecord(
        scenario=scenario,
        run=ScenarioRun(run_id=uuid4(), scenario_id=scenario.scenario_id,
            scenario_version=scenario.version, replay_of_run_id=source_id),
        schema_version=1, snapshot_sha256=payload_sha256(payload),
    )


def signature(result):
    return {
        "snapshot": payload_sha256(scenario_payload(result.scenario)),
        "status": result.run.status.value,
        "steps": [(item.step_id, item.status.value, item.output, item.error)
                  for item in result.step_results],
        "assertions": [(item.assertion_id, item.status.value, item.expected,
                        item.observed, item.message) for item in result.assertion_results],
        "events": [(item.sequence, item.event_type.value, item.step_id,
                    item.assertion_id, item.payload) for item in result.events],
    }


def test_replays_have_matching_observable_results_for_fixed_handlers_and_clock():
    scenario = sample_definition()
    source_id = uuid4()
    first = replay_scenario(replay_record(scenario, source_id), handlers(), clock=lambda: NOW)
    second = replay_scenario(replay_record(scenario, source_id), handlers(), clock=lambda: NOW)
    assert first.run.replay_of_run_id == second.run.replay_of_run_id == source_id
    assert first.run.run_id != second.run.run_id
    assert signature(first) == signature(second)
    assert first.run.status == second.run.status == ScenarioRunStatus.PASSED


def test_replay_requires_pending_record_with_replay_metadata():
    scenario = sample_definition()
    payload = scenario_payload(scenario)
    ordinary = ScenarioRunRecord(
        scenario=scenario, run=ScenarioRun(scenario_id=scenario.scenario_id,
            scenario_version=scenario.version), schema_version=1,
        snapshot_sha256=payload_sha256(payload),
    )
    with pytest.raises(ValueError, match="replay metadata"):
        replay_scenario(ordinary, handlers(), clock=lambda: NOW)
    terminal = ScenarioRunner(handlers(), clock=lambda: NOW).run(scenario)
    terminal_record = ScenarioRunRecord(
        scenario=scenario, run=terminal.run, schema_version=1,
        snapshot_sha256=payload_sha256(payload),
    )
    with pytest.raises(ValueError, match="pending"):
        replay_scenario(terminal_record, handlers(), clock=lambda: NOW)
