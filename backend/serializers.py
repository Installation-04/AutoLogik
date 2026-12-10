import json
from typing import Optional

from backend.models import Execution, Workflow
from backend.schemas import ExecutionResponse, WorkflowResponse


def workflow_out(wf: Workflow, count: int = 0, last_status: Optional[str] = None) -> WorkflowResponse:
    return WorkflowResponse(
        id=wf.id,
        name=wf.name,
        description=wf.description,
        is_active=wf.is_active,
        trigger_type=wf.trigger_type,
        trigger_config=json.loads(wf.trigger_config),
        steps=json.loads(wf.steps),
        webhook_path=f"/api/hooks/{wf.id}/{wf.webhook_token}" if wf.trigger_type == "webhook" and wf.webhook_token else None,
        created_at=wf.created_at,
        updated_at=wf.updated_at,
        execution_count=count,
        last_execution_status=last_status,
    )


def execution_out(ex: Execution, wf_name: Optional[str]) -> ExecutionResponse:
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
