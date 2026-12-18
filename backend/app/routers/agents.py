from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..agents import AGENTS
from ..database import get_db
from ..deps import get_current_user
from ..models import Agent, Subtask, Task, User
from ..schemas import AgentOut

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("", response_model=list[AgentOut])
def list_agents(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = {a.key: a for a in db.scalars(select(Agent)).all()}
    # What each agent is doing right now – only for this user's tasks.
    busy = {}
    for sub, title in db.execute(
        select(Subtask, Task.title).join(Task, Task.id == Subtask.task_id)
        .where(Task.user_id == user.id, Subtask.status.in_(("running", "awaiting_approval")))
    ).all():
        busy[sub.agent_key] = title

    out = []
    for key in AGENTS:  # keeps the canonical display order
        a = rows.get(key)
        if a is None:
            continue
        done = a.tasks_completed + a.tasks_failed
        out.append(AgentOut(
            key=a.key, name=a.name, description=a.description, status=a.status,
            tasks_completed=a.tasks_completed, tasks_failed=a.tasks_failed,
            success_rate=round(a.tasks_completed / done * 100, 1) if done else None,
            avg_seconds=round(a.total_seconds / a.tasks_completed, 2) if a.tasks_completed else None,
            last_active_at=a.last_active_at,
            current_task_title=busy.get(key),
        ))
    return out
