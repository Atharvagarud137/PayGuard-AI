"""Deterministic re-execution of a selected, persisted replay snapshot.

Handlers are deliberately caller-injected. This helper does not register live
payment operations or perform persistence.
"""
from app.domain.scenarios import ScenarioRunRecord, ScenarioRunStatus, ScenarioRunResult
from app.services.scenario_runner import ScenarioRunner


def replay_scenario(replay_record: ScenarioRunRecord, handlers: dict, *, clock=None) -> ScenarioRunResult:
    """Execute a pending replay record with injected handlers and preserve lineage."""
    if replay_record.run.status != ScenarioRunStatus.PENDING:
        raise ValueError("replay record must be pending")
    if replay_record.run.replay_of_run_id is None:
        raise ValueError("run record does not contain replay metadata")
    runner = ScenarioRunner(handlers, **({"clock": clock} if clock is not None else {}))
    return runner.run(
        replay_record.scenario, run_id=replay_record.run.run_id,
        replay_of_run_id=replay_record.run.replay_of_run_id,
        created_at=replay_record.run.created_at,
    )
