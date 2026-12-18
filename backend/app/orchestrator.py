"""LangGraph orchestration.

Flow:  manager → research → analyst → report → quality ─┬─(failed review, retries left)→ report
                                                        └─(accepted)→ execution → END

Which specialists actually run is decided by the Manager's plan; unplanned agents are skipped.
Each node wraps an agent with: cancellation check, subtask bookkeeping, status/metrics, logging
and the hand-off message to the next agent.
"""
import logging
import time
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy import func, select, update

from .agents import AGENTS
from .agents.context import RunContext, TaskCancelled
from .database import SessionLocal
from .llm import get_llm
from .logic import DEFAULT_INSTRUCTIONS, extract_summary, jsonable, next_in_plan
from .models import Agent, AgentLog, Subtask, Task, utcnow
from .vector_store import get_vector_store

logger = logging.getLogger(__name__)


class CrewState(TypedDict, total=False):
    prompt: str
    plan: list
    research: dict
    analysis: dict
    report: dict
    report_id: int
    quality: dict
    feedback: str
    retries: int
    execution: dict


# ---------------------------------------------------------------------------
# Agent status helpers
# ---------------------------------------------------------------------------
def refresh_agent_status(db, key: str) -> None:
    busy = db.scalar(
        select(func.count()).select_from(Subtask)
        .where(Subtask.agent_key == key, Subtask.status.in_(("running", "awaiting_approval")))
    )
    db.execute(update(Agent).where(Agent.key == key).values(status="working" if busy else "idle"))
    db.commit()


# ---------------------------------------------------------------------------
# Graph
# ---------------------------------------------------------------------------
def _route(current: str, state: CrewState) -> str:
    if current == "quality" and (state.get("quality") or {}).get("will_retry"):
        return "report"
    start = None if current == "manager" else current
    return next_in_plan(start, state.get("plan") or []) or END


def _make_router(current: str):
    def router(state: CrewState) -> str:
        return _route(current, state)

    return router


def _make_node(ctx: RunContext, key: str):
    agent = AGENTS[key]

    def node(state: CrewState) -> dict:
        db = ctx.db
        ctx.check_cancelled()
        sub = ctx.claim_subtask(key, DEFAULT_INSTRUCTIONS.get(key, ""))
        ctx.set_subtask(sub, "running")
        refresh_agent_status(db, key)
        ctx.log(key, f"Started: {sub.instruction[:200]}", subtask=sub)
        t0 = time.monotonic()
        try:
            result = agent.run(ctx, sub, state)
        except TaskCancelled:
            db.rollback()
            ctx.set_subtask(sub, "cancelled")
            refresh_agent_status(db, key)
            raise
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            logger.exception("Agent %s failed", key)
            ctx.set_subtask(sub, "failed", error=str(exc)[:2000])
            db.execute(update(Agent).where(Agent.key == key)
                       .values(tasks_failed=Agent.tasks_failed + 1, last_active_at=utcnow()))
            db.commit()
            ctx.log(key, f"Failed: {exc}", level="error", subtask=sub)
            refresh_agent_status(db, key)
            raise

        elapsed = time.monotonic() - t0
        output = result.output or result.update
        ctx.set_subtask(sub, "completed", output=jsonable({"summary": result.summary, **output}))
        db.execute(update(Agent).where(Agent.key == key).values(
            tasks_completed=Agent.tasks_completed + 1,
            total_seconds=Agent.total_seconds + elapsed,
            last_active_at=utcnow(),
        ))
        db.commit()
        refresh_agent_status(db, key)
        ctx.log(key, f"Finished in {elapsed:.1f}s: {result.summary[:300]}", subtask=sub)

        merged = {**state, **result.update}
        if key not in ("manager", "quality"):  # manager/quality send their own messages
            nxt = next_in_plan(key, merged.get("plan") or [])
            ctx.say(key, nxt or "user", result.summary, kind="output")
        return result.update

    return node


def build_graph(ctx: RunContext):
    graph = StateGraph(CrewState)
    # NB: node names must not collide with state keys, hence the suffix.
    names = {key: f"{key}_agent" for key in AGENTS}
    for key in AGENTS:
        graph.add_node(names[key], _make_node(ctx, key))
    targets = {**names, END: END}
    graph.add_edge(START, names["manager"])
    for key in AGENTS:
        graph.add_conditional_edges(names[key], _make_router(key), targets)
    return graph.compile()


# ---------------------------------------------------------------------------
# Task lifecycle
# ---------------------------------------------------------------------------
def run_task(task_id: int) -> None:
    """Entry point used by the thread pool, Celery worker and tests."""
    db = SessionLocal()
    try:
        claimed = db.execute(
            update(Task).where(Task.id == task_id, Task.status == "pending")
            .values(status="running", started_at=utcnow())
        )
        db.commit()
        if claimed.rowcount == 0:
            return  # already started elsewhere, cancelled, or not runnable

        task = db.get(Task, task_id)
        llm = get_llm()
        ctx = RunContext(db, task, llm, get_vector_store())
        ctx.log("manager", f"Task #{task.id} started (LLM mode: {llm.mode})")
        ctx.new_subtask("manager", "Understand the request, plan the work and delegate it to the specialist agents.")

        final = build_graph(ctx).invoke({"prompt": task.prompt, "retries": 0})
        _finish(ctx, final)
    except TaskCancelled:
        db.rollback()
        _after_cancel(db, task_id)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Task %s failed", task_id)
        db.rollback()
        _fail(db, task_id, exc)
    finally:
        try:
            for key in AGENTS:
                refresh_agent_status(db, key)
        finally:
            db.close()


def _finish(ctx: RunContext, final: dict) -> None:
    db, task = ctx.db, ctx.task
    db.refresh(task)
    if task.status == "cancelled":
        return
    report = final.get("report") or {}
    summary = extract_summary(report.get("content_md", ""))
    if not (final.get("quality") or {}).get("passed", True):
        summary = "⚠ Quality review flagged open issues. " + summary
    task.result_summary = summary
    task.status = "completed"
    task.completed_at = utcnow()
    db.commit()
    ctx.log("manager", "Task completed")
    ctx.say("manager", "user", "Task completed. The report is ready.", kind="final")


def _after_cancel(db, task_id: int) -> None:
    db.execute(update(Subtask).where(Subtask.task_id == task_id, Subtask.status.in_(("pending", "running", "awaiting_approval")))
               .values(status="cancelled", completed_at=utcnow()))
    db.add(AgentLog(task_id=task_id, agent_key="manager", level="warning", message="Run stopped: task was cancelled"))
    db.commit()


def _fail(db, task_id: int, exc: Exception) -> None:
    try:
        task = db.get(Task, task_id)
        if task is None or task.status == "cancelled":
            return
        task.status = "failed"
        task.error = f"{type(exc).__name__}: {exc}"[:2000]
        task.completed_at = utcnow()
        db.execute(update(Subtask).where(Subtask.task_id == task_id, Subtask.status == "pending")
                   .values(status="skipped"))
        db.add(AgentLog(task_id=task_id, agent_key="manager", level="error", message=f"Task failed: {exc}"[:4000]))
        db.commit()
    except Exception:  # noqa: BLE001
        logger.exception("Could not record failure for task %s", task_id)
        db.rollback()
