from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime


class WorkflowCreate(BaseModel):
    name: str
    description: Optional[str] = None
    is_active: bool = True
    trigger_type: str = "manual"
    trigger_config: Dict[str, Any] = {}
    steps: List[Dict[str, Any]] = []


class WorkflowUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None
    trigger_type: Optional[str] = None
    trigger_config: Optional[Dict[str, Any]] = None
    steps: Optional[List[Dict[str, Any]]] = None


class WorkflowResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    is_active: bool
    trigger_type: str
    trigger_config: Dict[str, Any]
    steps: List[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime
    execution_count: int = 0
    last_execution_status: Optional[str] = None


class ExecutionResponse(BaseModel):
    id: str
    workflow_id: str
    workflow_name: Optional[str] = None
    status: str
    trigger: str
    input_data: Dict[str, Any]
    step_results: List[Dict[str, Any]]
    error: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    duration_ms: Optional[int]
    created_at: datetime


class RunWorkflowRequest(BaseModel):
    input_data: Dict[str, Any] = {}
