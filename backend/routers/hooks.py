"""Public webhook trigger. Authenticated by the unguessable per-workflow token in the URL."""
import hmac
import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from backend import config
from backend.database import get_db
from backend.models import Execution, Workflow
from backend.service import runner

router = APIRouter()
_HIDDEN_HEADERS = {"authorization", "cookie", "proxy-authorization"}


def _handle(db: Session, workflow_id: str, token: str, payload: dict, wait: bool):
    wf = db.get(Workflow, workflow_id)
    # same error for unknown workflow and wrong token: don't leak which ids exist
    if not wf or not wf.webhook_token or not hmac.compare_digest(wf.webhook_token, token):
        raise HTTPException(404, "Not found")
    if wf.trigger_type != "webhook":
        raise HTTPException(400, "Workflow is not configured with a webhook trigger")
    if not wf.is_active:
        raise HTTPException(400, "Workflow is inactive")
    ex = runner.create(db, wf, "webhook", payload)
    future = runner.submit(ex.id)
    if wait:
        try:
            future.result(timeout=120)
        except Exception:  # noqa: BLE001
            pass
        db.expire_all()
        ex = db.get(Execution, ex.id)
    return {"execution_id": ex.id, "status": ex.status}


@router.api_route("/{workflow_id}/{token}", methods=["GET", "POST", "PUT"], status_code=202)
async def trigger(workflow_id: str, token: str, request: Request, wait: bool = False, db: Session = Depends(get_db)):
    raw = await request.body()
    if len(raw) > config.MAX_WEBHOOK_BODY_BYTES:
        raise HTTPException(413, "Payload too large")
    body: Any = None
    if raw:
        try:
            body = json.loads(raw)
        except ValueError:
            body = raw.decode("utf-8", errors="replace")
    payload = {
        "method": request.method,
        "query": dict(request.query_params),
        "headers": {k: v for k, v in request.headers.items() if k.lower() not in _HIDDEN_HEADERS},
        "body": body,
    }
    return await run_in_threadpool(_handle, db, workflow_id, token, payload, wait)
