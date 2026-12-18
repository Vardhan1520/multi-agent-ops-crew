from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Report, Task, User
from ..schemas import ReportListItem, ReportOut

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("", response_model=list[ReportListItem])
def list_reports(
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = select(Report).join(Task, Task.id == Report.task_id).where(Task.user_id == user.id)
    return db.scalars(q.order_by(Report.id.desc()).limit(limit)).all()


@router.get("/{report_id}", response_model=ReportOut)
def get_report(report_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    report = db.get(Report, report_id)
    task = db.get(Task, report.task_id) if report else None
    if report is None or task is None or task.user_id != user.id:
        raise HTTPException(status_code=404, detail="Report not found")
    return report
