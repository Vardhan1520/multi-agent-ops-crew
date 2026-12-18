import time
from datetime import timedelta

from sqlalchemy import update

from ..actions import ACTIONS, describe_actions, validate_params
from ..config import settings
from ..logic import jsonable, mock_action_proposals
from ..models import Approval, Execution, Report, utcnow
from .base import AgentResult, BaseAgent
from .context import TaskCancelled

MAX_ACTIONS = 5

SYSTEM = f"""You are the Execution Agent. Propose ONLY the operational actions the user explicitly asked for
(or that are clearly implied). If nothing was requested, return an empty list.

Allowed actions:
{describe_actions()}

Return JSON: {{"actions": [{{"action": "<name>", "params": {{...}}, "reason": "<why>"}}]}}"""


class ExecutionAgent(BaseAgent):
    key = "execution"
    name = "Execution Agent"
    description = "Performs operational actions. Sensitive actions pause for human approval first."

    def run(self, ctx, subtask, state):
        prompt = state["prompt"]
        report = state.get("report") or {}
        facts = (state.get("analysis") or {}).get("facts", {})
        title = report.get("title", ctx.task.title)

        raw = ctx.llm.json(
            SYSTEM,
            f"User request:\n{prompt}\n\nYour instruction:\n{subtask.instruction}\n\n"
            f"Analysis facts:\n{str(facts)[:4000]}\n\nReport title: {title}",
            mock=lambda: {"actions": mock_action_proposals(prompt, facts, title)},
        )
        proposals = raw.get("actions") if isinstance(raw.get("actions"), list) else []
        if len(proposals) > MAX_ACTIONS:
            ctx.log("execution", f"Ignoring {len(proposals) - MAX_ACTIONS} proposed action(s) above the limit of {MAX_ACTIONS}",
                    level="warning", subtask=subtask)
            proposals = proposals[:MAX_ACTIONS]

        outcomes = []
        for p in proposals:
            ctx.check_cancelled()
            outcomes.append(self._handle(ctx, subtask, p if isinstance(p, dict) else {}, report))

        if outcomes:
            self._append_to_report(ctx, state, outcomes)
        summary = ("No actions were requested." if not outcomes else
                   "; ".join(f"{o['action']}: {o['status']}" for o in outcomes))
        return AgentResult(update={"execution": {"actions": outcomes}}, summary=summary, output={"actions": outcomes})

    # ------------------------------------------------------------------
    def _handle(self, ctx, subtask, proposal: dict, report: dict) -> dict:
        db = ctx.db
        name = str(proposal.get("action", ""))
        params = proposal.get("params") or {}
        reason = str(proposal.get("reason") or "")[:1000]
        spec = ACTIONS.get(name)

        if spec is None:
            ctx.log("execution", f"Skipped unknown action {name!r}", level="warning", subtask=subtask)
            return {"action": name, "status": "skipped", "detail": "unknown action"}
        error = validate_params(spec, params)
        if error:
            ctx.log("execution", f"Skipped {name}: {error}", level="warning", subtask=subtask)
            return {"action": name, "status": "skipped", "detail": error}

        if name == "send_email" and "{{report}}" in str(params.get("body", "")):
            params = {**params, "body": str(params["body"]).replace("{{report}}", report.get("content_md", ""))}

        ex = Execution(task_id=ctx.task.id, subtask_id=subtask.id, action=name, params=jsonable(params),
                       reason=reason, status="pending", requires_approval=spec.sensitive)
        db.add(ex)
        db.commit()

        if spec.sensitive:
            decision = self._await_approval(ctx, subtask, ex, reason)
            if decision != "approved":
                ex.status = decision  # rejected | expired
                ex.completed_at = utcnow()
                db.commit()
                ctx.log("execution", f"{name} was {decision}; not executed", level="warning", subtask=subtask)
                return {"action": name, "status": decision, "execution_id": ex.id}

        try:
            result = spec.handler(db, ctx.task, params)
            ex.status, ex.result = "completed", jsonable(result)
            ctx.log("execution", f"{name} completed: {result}", subtask=subtask)
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            ex.status, ex.result = "failed", {"error": str(exc)[:500]}
            ctx.log("execution", f"{name} failed: {exc}", level="error", subtask=subtask)
        ex.completed_at = utcnow()
        db.commit()
        return {"action": name, "status": ex.status, "execution_id": ex.id, "result": ex.result}

    def _await_approval(self, ctx, subtask, ex: Execution, reason: str) -> str:
        """Create an approval request, pause the task, and poll the DB until a human decides."""
        db = ctx.db
        timeout = settings.approval_timeout_seconds
        approval = Approval(
            task_id=ctx.task.id, execution_id=ex.id, action=ex.action, details=ex.params, reason=reason,
            status="pending", expires_at=utcnow() + timedelta(seconds=timeout),
        )
        db.add(approval)
        ex.status = "awaiting_approval"
        ctx.task.status = "awaiting_approval"
        ctx.set_subtask(subtask, "awaiting_approval")  # commits
        ctx.log("execution", f"Waiting for human approval: {ex.action} {ex.params}", level="warning", subtask=subtask)
        ctx.say("execution", "user", f"Approval needed to run '{ex.action}'. Reason: {reason or 'n/a'}", kind="approval_request")

        deadline = time.monotonic() + timeout
        while True:
            db.refresh(approval)
            db.refresh(ctx.task)
            if ctx.task.status == "cancelled":
                raise TaskCancelled()
            if approval.status != "pending":
                break
            if time.monotonic() >= deadline:
                db.execute(update(Approval).where(Approval.id == approval.id, Approval.status == "pending")
                           .values(status="expired", note="No decision before the timeout"))
                db.commit()
                db.refresh(approval)
                break
            time.sleep(settings.approval_poll_seconds)

        ctx.task.status = "running"
        subtask.status = "running"
        ex.status = "pending"
        db.commit()
        ctx.say("user" if approval.status in ("approved", "rejected") else "system", "execution",
                f"Approval {approval.status}" + (f": {approval.note}" if approval.note else ""), kind="approval_decision")
        return approval.status

    def _append_to_report(self, ctx, state, outcomes: list[dict]) -> None:
        report_id = state.get("report_id")
        row = ctx.db.get(Report, report_id) if report_id else None
        if row is None:
            return
        lines = ["", "## Actions executed", "", "| Action | Outcome |", "| --- | --- |"]
        for o in outcomes:
            detail = o.get("detail") or (str(o["result"]) if o.get("result") else "")
            lines.append(f"| `{o['action']}` | {o['status']}{' – ' + detail if detail else ''} |".replace("\n", " "))
        row.content_md = row.content_md.rstrip() + "\n" + "\n".join(lines) + "\n"
        ctx.db.commit()
