from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, get_owned_task
from ..models import AgentLog, Approval, Conversation, Execution, Report, Task, User, utcnow
from ..runner import submit_task
from ..schemas import (
    ApprovalOut, ExecutionOut, ReportOut, SubtaskOut, TaskCreate, TaskDetailOut, TaskOut,
)

router = APIRouter(prefix="/tasks", tags=["tasks"])

ACTIVE = ("pending", "running", "awaiting_approval")


@router.post("", response_model=TaskOut, status_code=201)
def create_task(body: TaskCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    prompt = body.prompt.strip()
    title = (body.title or prompt.splitlines()[0]).strip()[:200]
    task = Task(user_id=user.id, title=title, prompt=prompt, status="pending" if body.start else "draft")
    db.add(task)
    db.flush()
    if body.start:
        db.add(Conversation(task_id=task.id, sender="user", recipient="manager", kind="instruction", content=prompt))
    db.commit()
    db.refresh(task)
    if body.start:
        submit_task(task.id)
        db.refresh(task)
    return task


@router.get("", response_model=list[TaskOut])
def list_tasks(
    status: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = select(Task).where(Task.user_id == user.id)
    if status:
        q = q.where(Task.status == status)
    return db.scalars(q.order_by(Task.id.desc()).limit(limit)).all()


@router.get("/{task_id}", response_model=TaskDetailOut)
def get_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task = get_owned_task(db, user, task_id)
    executions = db.scalars(select(Execution).where(Execution.task_id == task.id).order_by(Execution.id)).all()
    approvals = db.scalars(select(Approval).where(Approval.task_id == task.id).order_by(Approval.id)).all()
    report = db.scalar(select(Report).where(Report.task_id == task.id).order_by(Report.id.desc()))
    return TaskDetailOut(
        task=TaskOut.model_validate(task),
        subtasks=[SubtaskOut.model_validate(s) for s in task.subtasks],
        executions=[ExecutionOut.model_validate(e) for e in executions],
        approvals=[ApprovalOut.model_validate(a).model_copy(update={"task_title": task.title}) for a in approvals],
        report=ReportOut.model_validate(report) if report else None,
    )


@router.post("/{task_id}/cancel", response_model=TaskOut)
def cancel_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task = get_owned_task(db, user, task_id)
    if task.status not in ACTIVE:
        raise HTTPException(status_code=400, detail=f"A {task.status} task cannot be cancelled")
    task.status = "cancelled"
    task.completed_at = utcnow()
    db.execute(update(Approval).where(Approval.task_id == task.id, Approval.status == "pending")
               .values(status="expired", note="Task cancelled"))
    db.add(AgentLog(task_id=task.id, agent_key="manager", level="warning", message="Task cancelled by user"))
    db.commit()
    db.refresh(task)
    return task


@router.post("/{task_id}/run", response_model=TaskOut)
def run_draft(task_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Start a draft task (e.g. one created by the Execution agent as a follow-up)."""
    task = get_owned_task(db, user, task_id)
    if task.status != "draft":
        raise HTTPException(status_code=400, detail="Only draft tasks can be started")
    task.status = "pending"
    db.add(Conversation(task_id=task.id, sender="user", recipient="manager", kind="instruction", content=task.prompt))
    db.commit()
    submit_task(task.id)
    db.refresh(task)
    return task
