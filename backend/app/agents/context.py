from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..llm import LLMClient
from ..models import AgentLog, Conversation, Subtask, Task, utcnow
from ..vector_store import VectorStore


class TaskCancelled(Exception):
    """Raised inside a run when the user cancelled the task."""


class RunContext:
    """Everything an agent needs while a task is running. One instance per task run."""

    def __init__(self, db: Session, task: Task, llm: LLMClient, vectors: VectorStore):
        self.db = db
        self.task = task
        self.llm = llm
        self.vectors = vectors

    # -- observability -----------------------------------------------------
    def log(self, agent_key: str, message: str, level: str = "info", subtask: Subtask | None = None) -> None:
        self.db.add(AgentLog(
            task_id=self.task.id,
            subtask_id=subtask.id if subtask else None,
            agent_key=agent_key,
            level=level,
            message=message[:4000],
        ))
        self.db.commit()

    def say(self, sender: str, recipient: str, content: str, kind: str = "message") -> None:
        self.db.add(Conversation(
            task_id=self.task.id, sender=sender, recipient=recipient, kind=kind, content=content[:20000]
        ))
        self.db.commit()

    # -- control -----------------------------------------------------------
    def check_cancelled(self) -> None:
        self.db.refresh(self.task)
        if self.task.status == "cancelled":
            raise TaskCancelled()

    # -- subtasks ----------------------------------------------------------
    def new_subtask(self, agent_key: str, instruction: str) -> Subtask:
        last = self.db.scalar(
            select(func.coalesce(func.max(Subtask.position), 0)).where(Subtask.task_id == self.task.id)
        )
        sub = Subtask(task_id=self.task.id, agent_key=agent_key, instruction=instruction,
                      status="pending", position=(last or 0) + 1)
        self.db.add(sub)
        self.db.commit()
        return sub

    def claim_subtask(self, agent_key: str, default_instruction: str) -> Subtask:
        """Oldest pending subtask for this agent, or a new one (e.g. the report re-run after a failed review)."""
        sub = self.db.scalar(
            select(Subtask)
            .where(Subtask.task_id == self.task.id, Subtask.agent_key == agent_key, Subtask.status == "pending")
            .order_by(Subtask.position)
        )
        return sub or self.new_subtask(agent_key, default_instruction)

    def set_subtask(self, sub: Subtask, status: str, **fields) -> None:
        sub.status = status
        for k, v in fields.items():
            setattr(sub, k, v)
        if status == "running" and sub.started_at is None:
            sub.started_at = utcnow()
        if status in ("completed", "failed", "cancelled"):
            sub.completed_at = utcnow()
        self.db.commit()
