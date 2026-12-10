from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Execution, Workflow
from backend.schemas import ExecutionResponse
from backend.serializers import execution_out
from backend.service import ACTIVE, runner

router = APIRouter()


def _get(db: Session, execution_id: str) -> Execution:
    ex = db.get(Execution, execution_id)
    if not ex:
        raise HTTPException(404, "Execution not found")
    return ex


def _name(db: Session, ex: Execution) -> Optional[str]:
    wf = db.get(Workflow, ex.workflow_id)
    return wf.name if wf else None


@router.get("/", response_model=list[ExecutionResponse])
def list_executions(
    limit: int = 100,
    offset: int = 0,
    status: Optional[str] = None,
    workflow_id: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(Execution, Workflow.name).join(Workflow, Workflow.id == Execution.workflow_id, isouter=True)
    if status:
        q = q.filter(Execution.status == status)
    if workflow_id:
        q = q.filter(Execution.workflow_id == workflow_id)
    rows = q.order_by(desc(Execution.created_at)).offset(max(offset, 0)).limit(min(max(limit, 1), 500)).all()
    return [execution_out(ex, name) for ex, name in rows]


@router.get("/{execution_id}", response_model=ExecutionResponse)
def get_execution(execution_id: str, db: Session = Depends(get_db)):
    ex = _get(db, execution_id)
    return execution_out(ex, _name(db, ex))


@router.post("/{execution_id}/cancel", response_model=ExecutionResponse)
def cancel_execution(execution_id: str, db: Session = Depends(get_db)):
    ex = _get(db, execution_id)
    if not runner.cancel(db, ex):
        raise HTTPException(409, f"Execution is already {ex.status}")
    db.refresh(ex)
    return execution_out(ex, _name(db, ex))


@router.post("/{execution_id}/retry", response_model=ExecutionResponse, status_code=202)
def retry_execution(execution_id: str, db: Session = Depends(get_db)):
    """Start a new run of the same workflow with the same input."""
    import json

    old = _get(db, execution_id)
    wf = db.get(Workflow, old.workflow_id)
    if not wf:
        raise HTTPException(404, "Workflow no longer exists")
    if not wf.is_active:
        raise HTTPException(400, "Workflow is inactive")
    new = runner.create(db, wf, "retry", json.loads(old.input_data))
    runner.submit(new.id)
    return execution_out(new, wf.name)


@router.delete("/{execution_id}", status_code=204)
def delete_execution(execution_id: str, db: Session = Depends(get_db)):
    ex = _get(db, execution_id)
    if ex.status in ACTIVE:
        raise HTTPException(409, "Cancel the execution before deleting it")
    db.delete(ex)
    db.commit()
