"""Execution lifecycle: create, run in a worker pool, persist progress, cancel, recover."""
import json
import threading
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from backend import config
from backend.database import SessionLocal
from backend.engine.executor import WorkflowExecutor
from backend.models import Execution, Variable, Workflow, utcnow

ACTIVE = ("pending", "running")


class RunService:
    def __init__(self) -> None:
        self._pool: ThreadPoolExecutor | None = None
        self._cancelled: set[str] = set()
        self._lock = threading.Lock()
        self.executor = WorkflowExecutor()

    def create(self, db: Session, wf: Workflow, trigger: str, input_data: Dict[str, Any]) -> Execution:
        ex = Execution(workflow_id=wf.id, status="pending", trigger=trigger, input_data=json.dumps(input_data))
        db.add(ex)
        db.commit()
        db.refresh(ex)
        return ex

    def submit(self, execution_id: str) -> Future:
        with self._lock:
            if self._pool is None:  # lazily (re)created so the app can restart in-process (tests, reload)
                self._pool = ThreadPoolExecutor(max_workers=config.MAX_WORKERS, thread_name_prefix="autologik-run")
            pool = self._pool
        return pool.submit(self._run, execution_id)

    def cancel(self, db: Session, ex: Execution) -> bool:
        if ex.status not in ACTIVE:
            return False
        with self._lock:
            self._cancelled.add(ex.id)
        if ex.status == "pending":
            ex.status, ex.completed_at = "cancelled", utcnow()
            db.commit()
        return True

    def recover_interrupted(self) -> int:
        with SessionLocal() as db:
            rows = db.query(Execution).filter(Execution.status.in_(ACTIVE)).all()
            for ex in rows:
                ex.status, ex.error, ex.completed_at = "failed", "Interrupted by server restart", utcnow()
            db.commit()
            return len(rows)

    def purge_old(self, days: int) -> int:
        if days <= 0:
            return 0
        with SessionLocal() as db:
            n = (
                db.query(Execution)
                .filter(Execution.created_at < utcnow() - timedelta(days=days), Execution.status.notin_(ACTIVE))
                .delete(synchronize_session=False)
            )
            db.commit()
            return n

    def shutdown(self) -> None:
        with self._lock:
            pool, self._pool = self._pool, None
        if pool:
            pool.shutdown(wait=False, cancel_futures=True)

    # ── worker ───────────────────────────────────────────────────────────────

    def _run(self, execution_id: str) -> None:
        with SessionLocal() as db:
            ex = db.get(Execution, execution_id)
            if ex is None or ex.status == "cancelled":
                return
            wf = db.get(Workflow, ex.workflow_id)
            if wf is None:
                ex.status, ex.error, ex.completed_at = "failed", "Workflow no longer exists", utcnow()
                db.commit()
                return

            ex.status, ex.started_at = "running", utcnow()
            db.commit()

            variables = {v.key: v.value for v in db.query(Variable).all()}
            secrets = {v.key for v in db.query(Variable).filter(Variable.is_secret.is_(True)).all()}
            data = {"steps": json.loads(wf.steps), "trigger_type": wf.trigger_type}

            def on_step(results: list) -> None:
                ex.step_results = json.dumps(results)
                db.commit()

            try:
                result = self.executor.execute(
                    data,
                    json.loads(ex.input_data),
                    variables=variables,
                    secret_keys=secrets,
                    on_step=on_step,
                    cancel_check=lambda: execution_id in self._cancelled,
                )
                ex.status = result["status"]
                ex.step_results = json.dumps(result["step_results"])
                if ex.status == "failed":
                    failed = next((s for s in result["step_results"] if s.get("status") == "failed"), None)
                    ex.error = (failed or {}).get("error") or "Unknown error"
            except Exception as exc:  # noqa: BLE001
                ex.status, ex.error = "failed", f"Engine error: {exc}"
            finally:
                ex.completed_at = utcnow()
                ex.duration_ms = int((ex.completed_at - ex.started_at).total_seconds() * 1000)
                db.commit()
                with self._lock:
                    self._cancelled.discard(execution_id)


runner = RunService()
