from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Execution, Workflow, utcnow

router = APIRouter()


@router.get("/")
def stats(days: int = 7, db: Session = Depends(get_db)):
    days = min(max(days, 1), 90)
    since = (utcnow() - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)

    by_status = dict(db.query(Execution.status, func.count()).filter(Execution.created_at >= since).group_by(Execution.status).all())
    total = sum(by_status.values())
    finished = total - by_status.get("running", 0) - by_status.get("pending", 0)
    avg = db.query(func.avg(Execution.duration_ms)).filter(Execution.created_at >= since, Execution.duration_ms.isnot(None)).scalar()

    series = {(since + timedelta(days=i)).date().isoformat(): {"success": 0, "failed": 0, "other": 0} for i in range(days)}
    for created, status in db.query(Execution.created_at, Execution.status).filter(Execution.created_at >= since):
        bucket = series.get(created.date().isoformat())
        if bucket is not None:
            bucket["success" if status == "success" else "failed" if status == "failed" else "other"] += 1

    failing = (
        db.query(Workflow.id, Workflow.name, func.count(Execution.id).label("n"))
        .join(Execution, Execution.workflow_id == Workflow.id)
        .filter(Execution.status == "failed", Execution.created_at >= since)
        .group_by(Workflow.id, Workflow.name)
        .order_by(desc("n"))
        .limit(5)
        .all()
    )
    return {
        "days": days,
        "workflows_total": db.query(func.count(Workflow.id)).scalar(),
        "workflows_active": db.query(func.count(Workflow.id)).filter(Workflow.is_active.is_(True)).scalar(),
        "executions_total": total,
        "executions_running": by_status.get("running", 0) + by_status.get("pending", 0),
        "success_rate": round(by_status.get("success", 0) / finished * 100, 1) if finished else None,
        "avg_duration_ms": int(avg) if avg is not None else None,
        "by_status": by_status,
        "daily": [{"date": d, **v} for d, v in series.items()],
        "top_failing": [{"workflow_id": i, "name": n, "failures": c} for i, n, c in failing],
    }
