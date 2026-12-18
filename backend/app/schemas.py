import re
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- auth ----------
class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(max_length=255)
    password: str = Field(min_length=8, max_length=72)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if not _EMAIL_RE.match(v):
            raise ValueError("Invalid email address")
        return v


class LoginIn(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return v.strip().lower()


class UserOut(ORM):
    id: int
    email: str
    name: str
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- agents ----------
class AgentOut(BaseModel):
    key: str
    name: str
    description: str
    status: str
    tasks_completed: int
    tasks_failed: int
    success_rate: float | None
    avg_seconds: float | None
    last_active_at: datetime | None
    current_task_title: str | None = None


# ---------- tasks ----------
class TaskCreate(BaseModel):
    prompt: str = Field(min_length=5, max_length=5000)
    title: str | None = Field(default=None, max_length=200)
    start: bool = True  # False -> save as draft


class TaskOut(ORM):
    id: int
    title: str
    prompt: str
    status: str
    plan: list[dict[str, Any]] | None
    result_summary: str | None
    error: str | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class SubtaskOut(ORM):
    id: int
    task_id: int
    agent_key: str
    instruction: str
    status: str
    position: int
    output: dict[str, Any] | None
    error: str | None
    started_at: datetime | None
    completed_at: datetime | None


class ExecutionOut(ORM):
    id: int
    task_id: int
    action: str
    params: dict[str, Any] | None
    reason: str | None
    status: str
    requires_approval: bool
    result: dict[str, Any] | None
    created_at: datetime
    completed_at: datetime | None


class ApprovalOut(ORM):
    id: int
    task_id: int
    execution_id: int | None
    action: str
    details: dict[str, Any] | None
    reason: str | None
    status: str
    decided_at: datetime | None
    note: str | None
    created_at: datetime
    expires_at: datetime | None
    task_title: str | None = None


class DecisionIn(BaseModel):
    approve: bool
    note: str | None = Field(default=None, max_length=1000)


class ReportOut(ORM):
    id: int
    task_id: int
    title: str
    content_md: str
    quality_score: float | None
    quality_passed: bool | None
    quality_notes: dict[str, Any] | None
    created_at: datetime


class ReportListItem(ORM):
    id: int
    task_id: int
    title: str
    quality_score: float | None
    quality_passed: bool | None
    created_at: datetime


class TaskDetailOut(BaseModel):
    task: TaskOut
    subtasks: list[SubtaskOut]
    executions: list[ExecutionOut]
    approvals: list[ApprovalOut]
    report: ReportOut | None


class LogOut(ORM):
    id: int
    task_id: int | None
    agent_key: str
    level: str
    message: str
    created_at: datetime


class ConversationOut(ORM):
    id: int
    task_id: int | None
    sender: str
    recipient: str
    kind: str
    content: str
    created_at: datetime
