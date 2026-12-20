"""Scenario run creation and durable execution-evidence APIs."""

from uuid import UUID

from sqlalchemy import select

from fastapi import APIRouter, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from app.database import get_db
from app.domain.scenarios import ScenarioRunResult
from app.repositories.postgres_scenario_repository import PostgresScenarioRepository
from app.database_models import ScenarioDefinitionDB
from app.services.scenario_report import ScenarioRunReportV1, ScenarioRunReportV2, build_scenario_run_report

router = APIRouter(prefix="/api/v1", tags=["Scenario evidence"])


@router.post("/scenarios/{scenario_id}/versions/{version}/runs", status_code=201)
def create_scenario_run(scenario_id: str, version: int, db: Session = Depends(get_db)):
    repository = PostgresScenarioRepository(db)
    try:
        record = repository.create_run(scenario_id, version)
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return jsonable_encoder(record)


@router.post("/scenario-runs/{run_id}/evidence")
def persist_scenario_evidence(run_id: UUID, result: ScenarioRunResult, db: Session = Depends(get_db)):
    repository = PostgresScenarioRepository(db)
    try:
        stored = repository.persist_evidence(str(run_id), result)
        db.commit()
    except RuntimeError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return jsonable_encoder(stored)


@router.get("/scenario-runs/{run_id}/evidence")
def get_scenario_evidence(run_id: UUID, db: Session = Depends(get_db)):
    repository = PostgresScenarioRepository(db)
    stored = repository.get_evidence(str(run_id))
    if stored is None:
        run = repository.get_run(str(run_id))
        if run is None:
            raise HTTPException(status_code=404, detail="Scenario run not found")
        raise HTTPException(status_code=409, detail="Scenario run has no persisted terminal evidence")
    return jsonable_encoder(stored)


@router.get("/scenario-runs/{run_id}/timeline")
def get_scenario_timeline(run_id: UUID, db: Session = Depends(get_db)):
    repository = PostgresScenarioRepository(db)
    run = repository.get_run(str(run_id))
    if run is None:
        raise HTTPException(status_code=404, detail="Scenario run not found")
    return jsonable_encoder(repository.list_events(str(run_id)))


@router.get("/scenario-runs/{run_id}/report")
def get_scenario_run_report(run_id: UUID, db: Session = Depends(get_db)):
    repository = PostgresScenarioRepository(db)
    record = repository.get_run(str(run_id))
    if record is None:
        raise HTTPException(status_code=404, detail="Scenario run not found")
    evidence = repository.get_evidence(str(run_id))
    if evidence is None:
        raise HTTPException(status_code=409, detail="Scenario run has no persisted terminal evidence")
    try:
        report = build_scenario_run_report(record, evidence)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail="Stored scenario evidence is inconsistent") from exc
    return report.model_dump(mode="json")


@router.get("/scenario-run-reports/schema/{version}")
def get_scenario_report_schema(version: int):
    if version == 1:
        schema = ScenarioRunReportV1.model_json_schema()
    elif version == 2:
        schema = ScenarioRunReportV2.model_json_schema()
    else:
        raise HTTPException(status_code=404, detail="Scenario report schema version not found")
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    return schema

@router.post("/scenario-runs/{run_id}/replays", status_code=201)
def create_scenario_replay(run_id: UUID, db: Session = Depends(get_db)):
    """Create a pending replay record bound to a terminal run's frozen snapshot."""
    repository = PostgresScenarioRepository(db)
    try:
        replay = repository.create_replay_run(str(run_id))
        db.commit()
    except RuntimeError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return jsonable_encoder(replay)


@router.get("/scenarios")
def list_scenarios(db: Session = Depends(get_db)):
    """List immutable scenario identities and their available versions."""
    rows = db.execute(
        select(ScenarioDefinitionDB.scenario_id, ScenarioDefinitionDB.name,
               ScenarioDefinitionDB.description, ScenarioDefinitionDB.tags,
               ScenarioDefinitionDB.version)
        .order_by(ScenarioDefinitionDB.scenario_id, ScenarioDefinitionDB.version.desc())
    ).all()
    latest = {}
    for scenario_id, name, description, tags, version in rows:
        item = latest.setdefault(scenario_id, {
            "scenario_id": scenario_id, "name": name,
            "description": description, "tags": list(tags or []), "versions": [],
        })
        item["versions"].append(version)
    return list(latest.values())


@router.get("/scenarios/{scenario_id}/versions")
def list_scenario_versions(scenario_id: str, db: Session = Depends(get_db)):
    """Return verified immutable versions in ascending order."""
    repository = PostgresScenarioRepository(db)
    versions = repository.list_versions(scenario_id)
    if not versions:
        raise HTTPException(status_code=404, detail="Scenario not found")
    return [item.model_dump(mode="json") for item in versions]
