from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.database_models import CardDB, TransactionDB, ScenarioRunDB
from app.models import (
    Card,
    Transaction,
    TransactionStatus,
)
from app.repositories.postgres_card_repository import (
    PostgresCardRepository,
)
from app.repositories.postgres_scenario_repository import PostgresScenarioRepository
from app.services.scenario_report import classify_scenario_failure
from app.domain.scenarios import ScenarioRunStatus
from app.repositories.postgres_transaction_repository import (
    PostgresTransactionRepository,
)


router = APIRouter(
    prefix="/api/v1",
    tags=["Dashboard"],
)


# ============================================================================
# Dashboard Summary
# ============================================================================

@router.get("/dashboard/summary")
def get_dashboard_summary(
        db: Session = Depends(get_db),
) -> dict[str, int | float]:
    """
    Return dashboard metrics from the PostgreSQL transaction records.

    The database is the single source of truth for payment operations.
    """
    status_rows = db.execute(
        select(
            TransactionDB.status,
            func.count(TransactionDB.id),
        ).group_by(TransactionDB.status)
    ).all()

    counts = {
        str(status): int(count)
        for status, count in status_rows
    }

    total_transactions = sum(counts.values())

    successful = sum(
        counts.get(status.value, 0)
        for status in (
            TransactionStatus.SETTLED,
            TransactionStatus.REFUNDED,
            TransactionStatus.PARTIALLY_REFUNDED,
        )
    )

    pending = sum(
        counts.get(status.value, 0)
        for status in (
            TransactionStatus.AUTHORIZED,
            TransactionStatus.CAPTURED,
        )
    )

    declined = counts.get(TransactionStatus.DECLINED.value, 0)

    success_rate = (
        round((successful / total_transactions) * 100, 2)
        if total_transactions > 0
        else 0.0
    )

    return {
        "total_transactions": total_transactions,
        "successful": successful,
        "pending": pending,
        "declined": declined,
        "success_rate": success_rate,
    }


# ============================================================================
# Transaction List
# ============================================================================

@router.get("/transactions", response_model=List[Transaction])
def get_transactions(
        db: Session = Depends(get_db),
) -> List[Transaction]:
    """
    Return PostgreSQL-backed transactions, newest first.

    Lifecycle events are loaded with the transaction so conversion does not
    depend on a session that has already been closed.
    """
    statement = (
        select(TransactionDB)
        .options(selectinload(TransactionDB.events))
        .order_by(
            TransactionDB.created_at.desc(),
            TransactionDB.id.desc(),
        )
    )
    transaction_records = db.execute(
        statement
    ).scalars().all()

    return [
        PostgresTransactionRepository._to_domain_model(record)
        for record in transaction_records
    ]


# ============================================================================
# Card List
# ============================================================================

@router.get("/cards", response_model=List[Card])
def get_cards(
        db: Session = Depends(get_db),
) -> List[Card]:
    """
    Return PostgreSQL-backed cards, newest first.

    Card numbers remain masked by the domain model and API contract.
    """
    statement = select(CardDB).order_by(
        CardDB.created_at.desc(),
        CardDB.id.desc(),
    )
    card_records = db.execute(statement).scalars().all()

    return [
        PostgresCardRepository._to_domain_model(record)
        for record in card_records
    ]


@router.get("/dashboard/scenario-runs")
def get_scenario_run_overview(db: Session = Depends(get_db)) -> dict:
    """Return a bounded, evidence-backed overview of persisted scenario runs."""
    status_rows = db.execute(
        select(ScenarioRunDB.status, func.count(ScenarioRunDB.run_id))
        .group_by(ScenarioRunDB.status)
    ).all()
    status_counts = {str(status): int(count) for status, count in status_rows}
    repository = PostgresScenarioRepository(db)
    recent = repository.list_runs(limit=10)
    recent_runs = []
    for record in recent:
        evidence = repository.get_evidence(str(record.run.run_id))
        steps = [] if evidence is None else evidence.step_results
        assertions = [] if evidence is None else evidence.assertion_results
        recent_runs.append({
            "run_id": str(record.run.run_id),
            "scenario_id": record.run.scenario_id,
            "scenario_name": record.scenario.name,
            "scenario_version": record.run.scenario_version,
            "status": record.run.status.value,
            "created_at": record.run.created_at,
            "started_at": record.run.started_at,
            "finished_at": record.run.finished_at,
            "replay_of_run_id": None if record.run.replay_of_run_id is None else str(record.run.replay_of_run_id),
            "snapshot_sha256": record.snapshot_sha256,
            "failure_classification": classify_scenario_failure(
                record.run.status, steps, assertions, record.run.failure_reason,
            ),
            "total_steps": len(record.scenario.steps),
            "failed_steps": sum(item.status.value == "failed" for item in steps),
            "total_assertions": len(record.scenario.assertions),
            "failed_assertions": sum(item.status.value == "failed" for item in assertions),
            "report_available": evidence is not None and record.run.status in {
                ScenarioRunStatus.PASSED, ScenarioRunStatus.FAILED
            },
        })
    return {
        "total_runs": sum(status_counts.values()),
        "status_counts": status_counts,
        "recent_runs": recent_runs,
        "recent_limit": 10,
    }
