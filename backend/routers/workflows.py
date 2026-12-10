import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import and_, desc, func, select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Execution, Workflow, new_token, utcnow
from backend.schemas import (
    ExecutionResponse, RunWorkflowRequest, WorkflowCreate, WorkflowResponse, WorkflowUpdate,
)
from backend.serializers import execution_out, workflow_out
from backend.service import runner

router = APIRouter()


def _get(db: Session, workflow_id: str) -> Workflow:
    wf = db.get(Workflow, workflow_id)
    if not wf:
        raise HTTPException(404, "Workflow not found")
    return wf


def _one(db: Session, wf: Workflow) -> WorkflowResponse:
    count = db.query(func.count(Execution.id)).filter(Execution.workflow_id == wf.id).scalar() or 0
    last = db.query(Execution.status).filter(Execution.workflow_id == wf.id).order_by(desc(Execution.created_at)).first()
    return workflow_out(wf, count, last[0] if last else None)


@router.get("/", response_model=list[WorkflowResponse])
def list_workflows(db: Session = Depends(get_db)):
    counts = dict(db.execute(select(Execution.workflow_id, func.count()).group_by(Execution.workflow_id)).all())
    newest = select(Execution.workflow_id, func.max(Execution.created_at).label("m")).group_by(Execution.workflow_id).subquery()
    last = dict(
        db.execute(
            select(Execution.workflow_id, Execution.status).join(
                newest, and_(Execution.workflow_id == newest.c.workflow_id, Execution.created_at == newest.c.m)
            )
        ).all()
    )
    wfs = db.query(Workflow).order_by(desc(Workflow.created_at)).all()
    return [workflow_out(w, counts.get(w.id, 0), last.get(w.id)) for w in wfs]


def _from_create(data: WorkflowCreate) -> Workflow:
    return Workflow(
        name=data.name,
        description=data.description,
        is_active=data.is_active,
        trigger_type=data.trigger_type,
        trigger_config=json.dumps(data.trigger_config),
        steps=json.dumps([s.model_dump() for s in data.steps]),
    )


@router.post("/", response_model=WorkflowResponse, status_code=201)
def create_workflow(data: WorkflowCreate, db: Session = Depends(get_db)):
    wf = _from_create(data)
    db.add(wf)
    db.commit()
    return _one(db, wf)


@router.get("/{workflow_id}", response_model=WorkflowResponse)
def get_workflow(workflow_id: str, db: Session = Depends(get_db)):
    return _one(db, _get(db, workflow_id))


@router.put("/{workflow_id}", response_model=WorkflowResponse)
def update_workflow(workflow_id: str, data: WorkflowUpdate, db: Session = Depends(get_db)):
    wf = _get(db, workflow_id)
    patch = data.model_dump(exclude_unset=True)
    if "trigger_type" in patch or "trigger_config" in patch:
        # re-validate the resulting trigger as a whole
        from backend.schemas import _validate_trigger

        try:
            _validate_trigger(
                patch.get("trigger_type", wf.trigger_type),
                patch.get("trigger_config", json.loads(wf.trigger_config)),
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    for field in ("name", "description", "is_active", "trigger_type"):
        if patch.get(field, None) is not None:
            setattr(wf, field, patch[field])
    if data.trigger_config is not None:
        wf.trigger_config = json.dumps(data.trigger_config)
    if data.steps is not None:
        wf.steps = json.dumps([s.model_dump() for s in data.steps])
    wf.updated_at = utcnow()
    db.commit()
    return _one(db, wf)


@router.delete("/{workflow_id}", status_code=204)
def delete_workflow(workflow_id: str, db: Session = Depends(get_db)):
    wf = _get(db, workflow_id)
    db.query(Execution).filter(Execution.workflow_id == wf.id).delete(synchronize_session=False)
    db.delete(wf)
    db.commit()


@router.patch("/{workflow_id}/toggle")
def toggle_workflow(workflow_id: str, db: Session = Depends(get_db)):
    wf = _get(db, workflow_id)
    wf.is_active = not wf.is_active
    wf.updated_at = utcnow()
    db.commit()
    return {"id": wf.id, "is_active": wf.is_active}


@router.post("/{workflow_id}/duplicate", response_model=WorkflowResponse, status_code=201)
def duplicate_workflow(workflow_id: str, db: Session = Depends(get_db)):
    src = _get(db, workflow_id)
    copy = Workflow(
        name=f"{src.name} (copy)",
        description=src.description,
        is_active=False,
        trigger_type=src.trigger_type,
        trigger_config=src.trigger_config,
        steps=src.steps,
    )
    db.add(copy)
    db.commit()
    return _one(db, copy)


@router.get("/{workflow_id}/export")
def export_workflow(workflow_id: str, db: Session = Depends(get_db)):
    wf = _get(db, workflow_id)
    return {
        "name": wf.name,
        "description": wf.description,
        "trigger_type": wf.trigger_type,
        "trigger_config": json.loads(wf.trigger_config),
        "steps": json.loads(wf.steps),
    }


@router.post("/{workflow_id}/webhook/rotate", response_model=WorkflowResponse)
def rotate_webhook_token(workflow_id: str, db: Session = Depends(get_db)):
    wf = _get(db, workflow_id)
    wf.webhook_token = new_token()
    db.commit()
    return _one(db, wf)


@router.post("/{workflow_id}/run", response_model=ExecutionResponse)
def run_workflow(
    workflow_id: str,
    request: RunWorkflowRequest = RunWorkflowRequest(),
    wait: bool = True,
    db: Session = Depends(get_db),
):
    """Run now. With wait=true (default) the response is the finished execution; otherwise it returns immediately."""
    wf = _get(db, workflow_id)
    if not wf.is_active:
        raise HTTPException(400, "Workflow is inactive")
    ex = runner.create(db, wf, "manual", request.input_data)
    future = runner.submit(ex.id)
    if wait:
        try:
            future.result(timeout=600)
        except Exception:  # noqa: BLE001 - failures are recorded on the execution itself
            pass
        db.expire_all()
        ex = db.get(Execution, ex.id)
    return execution_out(ex, wf.name)


@router.get("/{workflow_id}/executions", response_model=list[ExecutionResponse])
def list_workflow_executions(workflow_id: str, limit: int = 50, offset: int = 0, db: Session = Depends(get_db)):
    wf = _get(db, workflow_id)
    rows = (
        db.query(Execution)
        .filter(Execution.workflow_id == workflow_id)
        .order_by(desc(Execution.created_at))
        .offset(max(offset, 0))
        .limit(min(max(limit, 1), 500))
        .all()
    )
    return [execution_out(e, wf.name) for e in rows]
