import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.database import get_db
from backend.models import Execution, Workflow
from backend.schemas import ExecutionResponse

router = APIRouter()


def _to_resp(ex: Execution, wf_name: str | None) -> ExecutionResponse:
    return ExecutionResponse(
        id=ex.id,
        workflow_id=ex.workflow_id,
        workflow_name=wf_name,
        status=ex.status,
        trigger=ex.trigger,
        input_data=json.loads(ex.input_data),
        step_results=json.loads(ex.step_results),
        error=ex.error,
        started_at=ex.started_at,
        completed_at=ex.completed_at,
        duration_ms=ex.duration_ms,
        created_at=ex.created_at,
    )


@router.get("/", response_model=list[ExecutionResponse])
def list_executions(limit: int = 100, db: Session = Depends(get_db)):
    execs = db.query(Execution).order_by(desc(Execution.created_at)).limit(limit).all()
    results = []
    wf_cache: dict[str, str | None] = {}
    for ex in execs:
        if ex.workflow_id not in wf_cache:
            wf = db.query(Workflow).filter(Workflow.id == ex.workflow_id).first()
            wf_cache[ex.workflow_id] = wf.name if wf else None
        results.append(_to_resp(ex, wf_cache[ex.workflow_id]))
    return results


@router.get("/{execution_id}", response_model=ExecutionResponse)
def get_execution(execution_id: str, db: Session = Depends(get_db)):
    ex = db.query(Execution).filter(Execution.id == execution_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Execution not found")
    wf = db.query(Workflow).filter(Workflow.id == ex.workflow_id).first()
    return _to_resp(ex, wf.name if wf else None)
