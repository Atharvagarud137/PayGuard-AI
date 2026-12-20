"""Command-line access to persisted scenarios and deterministic runner execution.

Execution handlers are explicitly supplied by the caller as a local Python
factory (module:callable). No default handler performs payment operations.
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path
from typing import Any

from app.database import SessionLocal
from app.domain.scenarios import ScenarioRunStatus
from app.repositories.postgres_scenario_repository import PostgresScenarioRepository
from app.services.scenario_replay import replay_scenario
from app.services.scenario_report import build_scenario_run_report
from app.services.scenario_runner import ScenarioRunner


def _json(value: Any) -> str:
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, default=str)


def _load_handlers(spec: str) -> dict:
    if ":" not in spec:
        raise ValueError("handler factory must use module:callable syntax")
    module_name, callable_name = spec.split(":", 1)
    if not module_name or not callable_name:
        raise ValueError("handler factory must use module:callable syntax")
    factory = getattr(importlib.import_module(module_name), callable_name, None)
    if not callable(factory):
        raise ValueError("handler factory is not callable")
    handlers = factory()
    if not isinstance(handlers, dict):
        raise ValueError("handler factory must return a handler dictionary")
    return handlers


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="payguard", description="Manage persisted PayGuard scenarios.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="List persisted scenario IDs and versions")
    show = commands.add_parser("show", help="Inspect one immutable scenario version")
    show.add_argument("scenario_id")
    show.add_argument("--version", type=int, required=True)
    run = commands.add_parser("run", help="Create and execute a saved scenario using injected local handlers")
    run.add_argument("scenario_id")
    run.add_argument("--version", type=int, required=True)
    run.add_argument("--handlers", required=True, help="Local handler factory: module:callable")
    replay = commands.add_parser("replay", help="Replay a terminal run's frozen scenario snapshot")
    replay.add_argument("run_id")
    replay.add_argument("--handlers", required=True, help="Local handler factory: module:callable")
    export = commands.add_parser("export", help="Export a terminal run report as JSON")
    export.add_argument("run_id")
    export.add_argument("--output", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        with SessionLocal() as db:
            repository = PostgresScenarioRepository(db)
            if args.command == "list":
                from sqlalchemy import select
                from app.database_models import ScenarioDefinitionDB
                rows = db.execute(
                    select(ScenarioDefinitionDB.scenario_id, ScenarioDefinitionDB.name,
                           ScenarioDefinitionDB.version)
                    .order_by(ScenarioDefinitionDB.scenario_id, ScenarioDefinitionDB.version)
                ).all()
                print(_json([{"scenario_id": row[0], "name": row[1], "version": row[2]} for row in rows]))
                return 0

            if args.command == "show":
                definition = repository.get_definition(args.scenario_id, args.version)
                if definition is None:
                    print("Scenario version not found.", file=sys.stderr)
                    return 2
                print(_json(definition.model_dump(mode="json")))
                return 0

            if args.command == "run":
                handlers = _load_handlers(args.handlers)
                record = repository.create_run(args.scenario_id, args.version)
                db.commit()
                result = ScenarioRunner(handlers).run(record.scenario, run_id=record.run.run_id)
                repository.persist_evidence(str(record.run.run_id), result)
                db.commit()
                print(_json({"run_id": str(record.run.run_id), "status": result.run.status.value,
                             "failed_steps": sum(x.status.value == "failed" for x in result.step_results),
                             "failed_assertions": sum(x.status.value == "failed" for x in result.assertion_results)}))
                return 0 if result.run.status == ScenarioRunStatus.PASSED else 1

            if args.command == "replay":
                handlers = _load_handlers(args.handlers)
                replay = repository.create_replay_run(args.run_id)
                db.commit()
                result = replay_scenario(replay, handlers)
                repository.persist_evidence(str(replay.run.run_id), result)
                db.commit()
                print(_json({"run_id": str(replay.run.run_id), "replay_of_run_id": args.run_id,
                             "status": result.run.status.value}))
                return 0 if result.run.status == ScenarioRunStatus.PASSED else 1

            if args.command == "export":
                record = repository.get_run(args.run_id)
                evidence = repository.get_evidence(args.run_id)
                if record is None or evidence is None:
                    print("Terminal run evidence not found.", file=sys.stderr)
                    return 2
                report = build_scenario_run_report(record, evidence)
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(_json(report.model_dump(mode="json")) + "\n", encoding="utf-8")
                print(_json({"run_id": args.run_id, "output": str(args.output), "schema_version": 2}))
                return 0
    except (ValueError, ImportError, AttributeError, OSError) as exc:
        print(f"payguard: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
