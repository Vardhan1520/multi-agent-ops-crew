from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..llm import get_llm
from ..models import (
    AgentLog, Approval, Conversation, Execution, Report, SalesRecord, Subtask, Task, User,
)
from ..vector_store import get_vector_store

router = APIRouter(tags=["system"])


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/settings/info")
def settings_info(user: User = Depends(get_current_user)):
    llm = get_llm()
    return {
        "llm_mode": "openai" if llm.enabled else "demo",
        "model": llm.model if llm.enabled else None,
        "task_runner": settings.task_runner,
        "approval_timeout_seconds": settings.approval_timeout_seconds,
        "quality_threshold": settings.quality_threshold,
        "max_report_retries": settings.max_report_retries,
        "vector_store": get_vector_store().available,
        "email_configured": bool(settings.smtp_host),
    }


@router.get("/stats")
def stats(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task_ids = select(Task.id).where(Task.user_id == user.id)
    by_status = dict(db.execute(
        select(Task.status, func.count()).where(Task.user_id == user.id).group_by(Task.status)
    ).all())

    finished = db.execute(
        select(Task.started_at, Task.completed_at)
        .where(Task.user_id == user.id, Task.status == "completed", Task.started_at.is_not(None),
               Task.completed_at.is_not(None))
        .order_by(Task.id.desc()).limit(50)
    ).all()
    durations = [(c - s).total_seconds() for s, c in finished]

    def count(model, col):
        return db.scalar(select(func.count()).select_from(model).where(col.in_(task_ids))) or 0

    return {
        "tasks": {"total": sum(by_status.values()), "by_status": by_status},
        "avg_task_seconds": round(sum(durations) / len(durations), 1) if durations else None,
        "pending_approvals": db.scalar(
            select(func.count()).select_from(Approval)
            .where(Approval.task_id.in_(task_ids), Approval.status == "pending")) or 0,
        "table_counts": {
            "tasks": sum(by_status.values()),
            "subtasks": count(Subtask, Subtask.task_id),
            "agent_logs": count(AgentLog, AgentLog.task_id),
            "conversations": count(Conversation, Conversation.task_id),
            "executions": count(Execution, Execution.task_id),
            "approvals": count(Approval, Approval.task_id),
            "reports": count(Report, Report.task_id),
            "sales_records": db.scalar(select(func.count()).select_from(SalesRecord)) or 0,
        },
    }
