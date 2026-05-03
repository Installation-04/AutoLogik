import json
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.database import get_db
from backend.models import Workflow, Execution
from backend.schemas import WorkflowCreate, WorkflowUpdate, WorkflowResponse, RunWorkflowRequest, ExecutionResponse
from backend.engine.executor import WorkflowExecutor

router = APIRouter()
_executor = WorkflowExecutor()


def _workflow_to_resp(wf: Workflow, db: Session) -> WorkflowResponse:
    exec_count = db.query(Execution).filter(Execution.workflow_id == wf.id).count()
    last_exec = (
        db.query(Execution)
        .filter(Execution.workflow_id == wf.id)
        .order_by(desc(Execution.created_at))
        .first()
    )
    return WorkflowResponse(
        id=wf.id,
        name=wf.name,
        description=wf.description,
        is_active=wf.is_active,
        trigger_type=wf.trigger_type,
        trigger_config=json.loads(wf.trigger_config),
        steps=json.loads(wf.steps),
        created_at=wf.created_at,
        updated_at=wf.updated_at,
        execution_count=exec_count,
        last_execution_status=last_exec.status if last_exec else None,
    )


def _exec_to_resp(ex: Execution, wf_name: str | None) -> ExecutionResponse:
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


@router.get("/", response_model=list[WorkflowResponse])
def list_workflows(db: Session = Depends(get_db)):
    wfs = db.query(Workflow).order_by(desc(Workflow.created_at)).all()
    return [_workflow_to_resp(wf, db) for wf in wfs]


@router.post("/", response_model=WorkflowResponse, status_code=201)
def create_workflow(data: WorkflowCreate, db: Session = Depends(get_db)):
    wf = Workflow(
        name=data.name,
        description=data.description,
        is_active=data.is_active,
        trigger_type=data.trigger_type,
        trigger_config=json.dumps(data.trigger_config),
        steps=json.dumps(data.steps),
    )
    db.add(wf)
    db.commit()
    db.refresh(wf)
    return _workflow_to_resp(wf, db)


@router.get("/{workflow_id}", response_model=WorkflowResponse)
def get_workflow(workflow_id: str, db: Session = Depends(get_db)):
    wf = db.query(Workflow).filter(Workflow.id == workflow_id).first()
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return _workflow_to_resp(wf, db)


@router.put("/{workflow_id}", response_model=WorkflowResponse)
def update_workflow(workflow_id: str, data: WorkflowUpdate, db: Session = Depends(get_db)):
    wf = db.query(Workflow).filter(Workflow.id == workflow_id).first()
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")

    if data.name is not None:
        wf.name = data.name
    if data.description is not None:
        wf.description = data.description
    if data.is_active is not None:
        wf.is_active = data.is_active
    if data.trigger_type is not None:
        wf.trigger_type = data.trigger_type
    if data.trigger_config is not None:
        wf.trigger_config = json.dumps(data.trigger_config)
    if data.steps is not None:
        wf.steps = json.dumps(data.steps)

    wf.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(wf)
    return _workflow_to_resp(wf, db)


@router.delete("/{workflow_id}", status_code=204)
def delete_workflow(workflow_id: str, db: Session = Depends(get_db)):
    wf = db.query(Workflow).filter(Workflow.id == workflow_id).first()
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    db.delete(wf)
    db.commit()


@router.patch("/{workflow_id}/toggle")
def toggle_workflow(workflow_id: str, db: Session = Depends(get_db)):
    wf = db.query(Workflow).filter(Workflow.id == workflow_id).first()
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    wf.is_active = not wf.is_active
    wf.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": wf.id, "is_active": wf.is_active}


@router.post("/{workflow_id}/run", response_model=ExecutionResponse)
def run_workflow(
    workflow_id: str,
    request: RunWorkflowRequest = RunWorkflowRequest(),
    db: Session = Depends(get_db),
):
    wf = db.query(Workflow).filter(Workflow.id == workflow_id).first()
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    if not wf.is_active:
        raise HTTPException(status_code=400, detail="Workflow is inactive")

    execution = Execution(
        workflow_id=workflow_id,
        status="running",
        trigger="manual",
        input_data=json.dumps(request.input_data),
        started_at=datetime.now(timezone.utc),
    )
    db.add(execution)
    db.commit()
    db.refresh(execution)

    workflow_data = {
        "steps": json.loads(wf.steps),
        "trigger_type": wf.trigger_type,
        "trigger_config": json.loads(wf.trigger_config),
    }

    started = datetime.now(timezone.utc)
    result = _executor.execute(workflow_data, request.input_data)
    completed = datetime.now(timezone.utc)

    execution.status = result["status"]
    execution.step_results = json.dumps(result["step_results"])
    execution.completed_at = completed
    execution.duration_ms = int((completed - started).total_seconds() * 1000)

    if result["status"] == "failed":
        failed = next((s for s in result["step_results"] if s.get("status") == "failed"), None)
        execution.error = failed.get("error") if failed else "Unknown error"

    db.commit()
    db.refresh(execution)
    return _exec_to_resp(execution, wf.name)


@router.get("/{workflow_id}/executions", response_model=list[ExecutionResponse])
def list_workflow_executions(workflow_id: str, limit: int = 50, db: Session = Depends(get_db)):
    wf = db.query(Workflow).filter(Workflow.id == workflow_id).first()
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")

    execs = (
        db.query(Execution)
        .filter(Execution.workflow_id == workflow_id)
        .order_by(desc(Execution.created_at))
        .limit(limit)
        .all()
    )
    return [_exec_to_resp(ex, wf.name) for ex in execs]
