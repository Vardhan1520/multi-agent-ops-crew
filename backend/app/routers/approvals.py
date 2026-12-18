from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import AgentLog, Approval, Conversation, Task, User, utcnow
from ..schemas import ApprovalOut, DecisionIn

router = APIRouter(prefix="/approvals", tags=["approvals"])


def _out(a: Approval) -> ApprovalOut:
    return ApprovalOut.model_validate(a).model_copy(update={"task_title": a.task.title if a.task else None})


@router.get("", response_model=list[ApprovalOut])
def list_approvals(
    status: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = select(Approval).join(Task, Task.id == Approval.task_id).where(Task.user_id == user.id)
    if status:
        q = q.where(Approval.status == status)
    return [_out(a) for a in db.scalars(q.order_by(Approval.id.desc()).limit(limit)).all()]


@router.post("/{approval_id}/decision", response_model=ApprovalOut)
def decide(approval_id: int, body: DecisionIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    approval = db.get(Approval, approval_id)
    task = db.get(Task, approval.task_id) if approval else None
    if approval is None or task is None or task.user_id != user.id:
        raise HTTPException(status_code=404, detail="Approval not found")

    new_status = "approved" if body.approve else "rejected"
    # Conditional update so a decision can't race with expiry/cancellation or be applied twice.
    res = db.execute(
        update(Approval).where(Approval.id == approval_id, Approval.status == "pending")
        .values(status=new_status, decided_by=user.id, decided_at=utcnow(), note=body.note)
    )
    if res.rowcount == 0:
        db.rollback()
        raise HTTPException(status_code=409, detail="This approval has already been decided or has expired")
    db.add(AgentLog(task_id=task.id, agent_key="execution", level="info",
                    message=f"{user.name} {new_status} '{approval.action}'" + (f": {body.note}" if body.note else "")))
    db.commit()
    db.refresh(approval)
    return _out(approval)
