"""Read-only monitoring endpoints: agent logs, agent-to-agent conversations, executions."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, get_owned_task
from ..models import AgentLog, Conversation, Execution, Task, User
from ..schemas import ConversationOut, ExecutionOut, LogOut

router = APIRouter(tags=["activity"])


def _my_task_ids(user: User):
    return select(Task.id).where(Task.user_id == user.id)


@router.get("/tasks/{task_id}/logs", response_model=list[LogOut])
def task_logs(
    task_id: int,
    after_id: int = 0,
    limit: int = Query(500, ge=1, le=2000),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    get_owned_task(db, user, task_id)
    q = select(AgentLog).where(AgentLog.task_id == task_id, AgentLog.id > after_id).order_by(AgentLog.id).limit(limit)
    return db.scalars(q).all()


@router.get("/tasks/{task_id}/conversations", response_model=list[ConversationOut])
def task_conversations(task_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_owned_task(db, user, task_id)
    return db.scalars(select(Conversation).where(Conversation.task_id == task_id).order_by(Conversation.id)).all()


@router.get("/logs", response_model=list[LogOut])
def all_logs(
    task_id: int | None = None,
    agent: str | None = None,
    level: str | None = None,
    limit: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = select(AgentLog).where(AgentLog.task_id.in_(_my_task_ids(user)))
    if task_id:
        q = q.where(AgentLog.task_id == task_id)
    if agent:
        q = q.where(AgentLog.agent_key == agent)
    if level:
        q = q.where(AgentLog.level == level)
    return db.scalars(q.order_by(AgentLog.id.desc()).limit(limit)).all()


@router.get("/conversations", response_model=list[ConversationOut])
def all_conversations(
    task_id: int | None = None,
    limit: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = select(Conversation).where(Conversation.task_id.in_(_my_task_ids(user)))
    if task_id:
        q = q.where(Conversation.task_id == task_id)
    return db.scalars(q.order_by(Conversation.id.desc()).limit(limit)).all()


@router.get("/executions", response_model=list[ExecutionOut])
def all_executions(
    task_id: int | None = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = select(Execution).where(Execution.task_id.in_(_my_task_ids(user)))
    if task_id:
        q = q.where(Execution.task_id == task_id)
    return db.scalars(q.order_by(Execution.id.desc()).limit(limit)).all()
