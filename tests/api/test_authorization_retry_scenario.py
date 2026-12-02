import json
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select

from app.database_models import (
    AuditEventDB,
    CardDB,
    IdempotencyRecordDB,
    TransactionDB,
)
from app.domain.scenarios import (
    ScenarioAction,
    ScenarioAssertionDefinition,
    ScenarioAssertionKind,
    ScenarioDefinition,
    ScenarioRunStatus,
    ScenarioStepDefinition,
)
from app.models import TransactionStatus
from app.repositories.postgres_scenario_repository import (
    PostgresScenarioRepository,
)
from app.services.scenario_runner import ScenarioRunner


NOW = datetime(2026, 12, 2, 3, 30, tzinfo=timezone.utc)


def test_authorization_retry_after_response_loss_as_persisted_scenario(
        client,
        issued_card,
        db_session,
):
    """Drive a real synthetic authorization fault/retry through the scenario runner."""
    idempotency_key = "scenario-authorization-retry-2026-12-02"
    payload = {
        "card_id": issued_card["card_id"],
        "amount": "1000.00",
        "merchant_id": "merchant-scenario-retry-001",
    }
    definition = ScenarioDefinition(
        scenario_id="authorization-retry-after-loss",
        name="Authorization retry after committed response loss",
        description=(
            "A synthetic 504 follows a committed authorization; the same-key "
            "retry must replay the original response without a second mutation."
        ),
        tags=["synthetic", "authorization", "idempotency", "retry"],
        created_at=NOW,
        steps=[
            ScenarioStepDefinition(
                step_id="response_loss",
                action=ScenarioAction.RESPONSE_LOSS_AFTER_COMMIT,
                parameters={
                    "card_id": issued_card["card_id"],
                    "amount": Decimal("1000.00"),
                    "merchant_id": payload["merchant_id"],
                    "idempotency_key": idempotency_key,
                },
            ),
            ScenarioStepDefinition(
                step_id="same_key_retry",
                action=ScenarioAction.RETRY,
                parameters={
                    "card_id": issued_card["card_id"],
                    "amount": Decimal("1000.00"),
                    "merchant_id": payload["merchant_id"],
                    "idempotency_key": idempotency_key,
                },
                depends_on=["response_loss"],
            ),
            ScenarioStepDefinition(
                step_id="verify_persisted_state",
                action=ScenarioAction.VERIFY,
                parameters={
                    "card_id": issued_card["card_id"],
                    "idempotency_key": idempotency_key,
                },
                depends_on=["same_key_retry"],
            ),
        ],
        assertions=[
            ScenarioAssertionDefinition(
                assertion_id="original_response_replayed",
                kind=ScenarioAssertionKind.IDEMPOTENCY_REPLAY,
                target_step_id="same_key_retry",
                expected=True,
            ),
            ScenarioAssertionDefinition(
                assertion_id="single_transaction",
                kind=ScenarioAssertionKind.TRANSACTION_COUNT,
                target_step_id="verify_persisted_state",
                expected=1,
            ),
            ScenarioAssertionDefinition(
                assertion_id="authorization_still_committed",
                kind=ScenarioAssertionKind.TRANSACTION_STATUS,
                target_step_id="verify_persisted_state",
                expected=TransactionStatus.AUTHORIZED,
            ),
            ScenarioAssertionDefinition(
                assertion_id="balance_debited_once",
                kind=ScenarioAssertionKind.AMOUNT_INVARIANT,
                target_step_id="verify_persisted_state",
                expected=Decimal("4000.00"),
            ),
        ],
    )

    repository = PostgresScenarioRepository(db_session)
    repository.add_definition(definition)

    created = client.post(
        "/api/v1/scenarios/authorization-retry-after-loss/versions/1/runs"
    )
    assert created.status_code == 201, created.text
    run_id = created.json()["run"]["run_id"]

    def inject_response_loss(parameters, _outputs):
        response = client.post(
            "/api/v1/transactions/authorize",
            json={
                "card_id": parameters["card_id"],
                "amount": str(parameters["amount"]),
                "merchant_id": parameters["merchant_id"],
            },
            headers={
                "Idempotency-Key": parameters["idempotency_key"],
                "X-Simulate-Failure": "POST_COMMIT_RESPONSE_LOSS",
            },
        )
        record = db_session.execute(
            select(IdempotencyRecordDB).where(
                IdempotencyRecordDB.idempotency_key
                == parameters["idempotency_key"]
            )
        ).scalar_one()
        stored_response = json.loads(record.response_json)
        return {
            "http_status": response.status_code,
            "transaction_id": stored_response["transaction_id"],
            "stored_status": stored_response["status"],
            "stored_authorized_amount": str(
                stored_response["authorized_amount"]
            ),
        }

    def retry_same_key(parameters, outputs):
        original = outputs["response_loss"]
        response = client.post(
            "/api/v1/transactions/authorize",
            json={
                "card_id": parameters["card_id"],
                "amount": str(parameters["amount"]),
                "merchant_id": parameters["merchant_id"],
            },
            headers={"Idempotency-Key": parameters["idempotency_key"]},
        )
        body = response.json()
        replayed = (
            response.status_code == 200
            and body.get("transaction_id") == original["transaction_id"]
            and body.get("status") == original["stored_status"]
            and Decimal(str(body.get("authorized_amount")))
            == Decimal(original["stored_authorized_amount"])
        )
        return {
            "http_status": response.status_code,
            "idempotency_replay": replayed,
            "transaction_id": str(body.get("transaction_id") or ""),
        }

    def verify_persisted_state(parameters, outputs):
        transaction_id = outputs["same_key_retry"]["transaction_id"]
        transaction = db_session.get(TransactionDB, transaction_id)
        card = db_session.get(CardDB, parameters["card_id"])
        transactions = db_session.execute(
            select(TransactionDB).where(
                TransactionDB.card_id == parameters["card_id"]
            )
        ).scalars().all()
        audit_events = db_session.execute(
            select(AuditEventDB).where(
                AuditEventDB.transaction_id == transaction_id
            )
        ).scalars().all()
        idempotency_records = db_session.execute(
            select(IdempotencyRecordDB).where(
                IdempotencyRecordDB.idempotency_key
                == parameters["idempotency_key"]
            )
        ).scalars().all()
        if transaction is None or card is None:
            raise RuntimeError("Committed authorization state was not found")
        return {
            "transaction_count": len(transactions),
            "transaction_status": transaction.status,
            "amount_invariant": card.balance,
            "audit_count": len(audit_events),
            "idempotency_record_count": len(idempotency_records),
        }

    result = ScenarioRunner(
        {
            ScenarioAction.RESPONSE_LOSS_AFTER_COMMIT: inject_response_loss,
            ScenarioAction.RETRY: retry_same_key,
            ScenarioAction.VERIFY: verify_persisted_state,
        },
        clock=lambda: NOW,
    ).run(definition, run_id=run_id)

    assert result.run.status == ScenarioRunStatus.PASSED
    assert [step.step_id for step in result.step_results] == [
        "response_loss",
        "same_key_retry",
        "verify_persisted_state",
    ]
    assert result.step_results[0].output["http_status"] == 504
    assert result.step_results[1].output["http_status"] == 200
    assert result.step_results[1].output["idempotency_replay"] is True
    assert result.step_results[2].output["audit_count"] == 1
    assert result.step_results[2].output["idempotency_record_count"] == 1
    assert all(
        assertion.status.value == "passed"
        for assertion in result.assertion_results
    )

    evidence_body = repository._evidence_json(
        result.model_dump(mode="python")
    )
    submitted = client.post(
        f"/api/v1/scenario-runs/{run_id}/evidence",
        json=evidence_body,
    )
    assert submitted.status_code == 200, submitted.text

    evidence = client.get(f"/api/v1/scenario-runs/{run_id}/evidence")
    assert evidence.status_code == 200, evidence.text
    assert evidence.json()["run"]["status"] == "passed"
    assert [
        item["status"] for item in evidence.json()["assertion_results"]
    ] == ["passed", "passed", "passed", "passed"]

    timeline = client.get(f"/api/v1/scenario-runs/{run_id}/timeline")
    assert timeline.status_code == 200, timeline.text
    completed_steps = [
        event["step_id"]
        for event in timeline.json()
        if event["event_type"] == "step_completed"
    ]
    assert completed_steps == [
        "response_loss",
        "same_key_retry",
        "verify_persisted_state",
    ]
