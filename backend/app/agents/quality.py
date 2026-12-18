import json

from ..config import settings
from ..logic import structural_issues
from ..models import Report
from .base import AgentResult, BaseAgent

SYSTEM = """You are the Quality Agent. Review the report against the user's request and the source analysis data.
Check: (1) every figure in the report is supported by the data, (2) the request is fully answered,
(3) recommendations are specific and follow from the findings, (4) clarity and structure.
Return JSON: {"score": <0-10 number>, "issues": ["..."], "feedback": "<concrete instructions to fix the issues, or empty>"}.
Be strict about invented numbers."""


class QualityAgent(BaseAgent):
    key = "quality"
    name = "Quality Agent"
    description = "Reviews the report for accuracy, completeness and clarity; can send it back for revision."

    def run(self, ctx, subtask, state):
        report = state["report"]
        md = report["content_md"]
        retries = state.get("retries", 0)
        structural = structural_issues(md)

        def mock() -> dict:
            return {"score": max(0.0, 10.0 - 2.5 * len(structural)), "issues": [], "feedback": ""}

        review = ctx.llm.json(
            SYSTEM,
            f"User request:\n{state['prompt']}\n\nAnalysis facts:\n"
            f"{json.dumps((state.get('analysis') or {}).get('facts', {}), default=str)[:6000]}\n\nReport:\n{md[:12000]}",
            mock=mock,
        )
        try:
            score = float(review.get("score", 0))
        except (TypeError, ValueError):
            score = 0.0
        issues = structural + [str(i) for i in (review.get("issues") or [])]
        passed = score >= settings.quality_threshold and not structural
        will_retry = (not passed) and retries < settings.max_report_retries
        feedback = "\n".join(
            [str(review.get("feedback") or "")] + [f"- {i}" for i in structural]
        ).strip()

        quality = {"score": score, "passed": passed, "issues": issues, "feedback": feedback, "will_retry": will_retry}
        ctx.log("quality", f"Score {score:.1f}/10 – {'passed' if passed else 'needs revision'}"
                + (f" ({len(issues)} issue(s))" if issues else ""), level="info" if passed else "warning", subtask=subtask)

        update: dict = {"quality": quality}
        if will_retry:
            ctx.say("quality", "report", feedback or "Please improve the report.", kind="feedback")
            update.update(feedback=feedback, retries=retries + 1)
            summary = f"Score {score:.1f}/10 – sent back to the Report Agent for revision."
        else:
            row = Report(
                task_id=ctx.task.id, title=report["title"], content_md=md,
                quality_score=score, quality_passed=passed,
                quality_notes={"issues": issues, "feedback": feedback},
            )
            ctx.db.add(row)
            ctx.db.commit()
            ctx.vectors.add(f"report-{row.id}", md[:8000], {"task_id": ctx.task.id, "title": report["title"][:200]})
            update["report_id"] = row.id
            summary = f"Score {score:.1f}/10 – " + ("approved." if passed else "delivered with open quality issues.")
            ctx.say("quality", "user", summary, kind="final")
        return AgentResult(update=update, summary=summary, output=quality)
