"""Registry of operations the Execution agent is allowed to perform.

Anything marked `sensitive` is gated behind a human approval before it runs.
To add a new capability: write a handler, register it in ACTIONS, done.
"""
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Callable

from sqlalchemy import update
from sqlalchemy.orm import Session

from .config import settings
from .logic import EMAIL_RE
from .models import SalesRecord, Task


@dataclass(frozen=True)
class ActionSpec:
    name: str
    description: str
    sensitive: bool
    required: tuple[str, ...]
    handler: Callable[[Session, Task, dict], dict]


def _create_followup_task(db: Session, task: Task, params: dict) -> dict:
    follow = Task(
        user_id=task.user_id,
        title=str(params["title"])[:200],
        prompt=str(params["prompt"]),
        status="draft",
    )
    db.add(follow)
    db.commit()
    return {"task_id": follow.id, "note": "Created as a draft. Start it from the Tasks page when ready."}


def _flag_sales_records(db: Session, task: Task, params: dict) -> dict:
    conditions = []
    if params.get("product"):
        conditions.append(SalesRecord.product == str(params["product"]))
    if params.get("region"):
        conditions.append(SalesRecord.region == str(params["region"]))
    if not conditions:
        raise ValueError("flag_sales_records needs a 'product' and/or a 'region'")
    reason = str(params.get("reason") or "Flagged by Ops Crew")[:255]
    res = db.execute(update(SalesRecord).where(*conditions).values(flagged=True, flag_reason=reason))
    db.commit()
    return {"rows_flagged": res.rowcount}


def _send_email(db: Session, task: Task, params: dict) -> dict:
    to = str(params["to"]).strip()
    if not EMAIL_RE.fullmatch(to):
        raise ValueError(f"Invalid recipient address: {to!r}")
    if not settings.smtp_host:
        # No SMTP server configured: record what would have been sent instead of pretending.
        return {"delivered": False, "simulated": True, "to": to,
                "note": "SMTP_HOST is not configured, so no email was sent."}
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = settings.smtp_from, to, str(params["subject"])[:200]
    msg.set_content(str(params["body"]))
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
        smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(msg)
    return {"delivered": True, "to": to}


ACTIONS: dict[str, ActionSpec] = {
    "create_followup_task": ActionSpec(
        "create_followup_task",
        "Create a draft follow-up task. params: title, prompt.",
        sensitive=False, required=("title", "prompt"), handler=_create_followup_task,
    ),
    "flag_sales_records": ActionSpec(
        "flag_sales_records",
        "Flag sales records in the database for review. params: product and/or region, reason.",
        sensitive=True, required=(), handler=_flag_sales_records,
    ),
    "send_email": ActionSpec(
        "send_email",
        "Send an email. params: to, subject, body (use the literal text {{report}} to insert the final report).",
        sensitive=True, required=("to", "subject", "body"), handler=_send_email,
    ),
}


def validate_params(spec: ActionSpec, params: object) -> str | None:
    """Return an error message, or None if the params are acceptable."""
    if not isinstance(params, dict):
        return "params must be an object"
    for key in spec.required:
        if not str(params.get(key, "")).strip():
            return f"missing required param '{key}'"
    return None


def describe_actions() -> str:
    return "\n".join(f"- {a.name} ({'needs approval' if a.sensitive else 'no approval'}): {a.description}"
                     for a in ACTIONS.values())
