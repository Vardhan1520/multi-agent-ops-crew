import json

from ..logic import render_report_md
from .base import AgentResult, BaseAgent

SYSTEM = """You are the Report Agent. Write a professional operations report in Markdown for a business reader.

Required structure:
# <Title>
## Executive summary
## Key findings   (use specific figures from the analysis; tables are welcome)
## Problems identified
## Recommendations   (prioritized, concrete, actionable)
## Methodology and data notes

Use ONLY numbers present in the provided analysis data. Do not invent figures or causes you cannot support;
label hypotheses as hypotheses. If reviewer feedback is provided, fix every issue it lists."""


class ReportAgent(BaseAgent):
    key = "report"
    name = "Report Agent"
    description = "Turns research and analysis into a clear, structured report with recommendations."

    def run(self, ctx, subtask, state):
        prompt = state["prompt"]
        analysis = state.get("analysis") or {}
        research_brief = (state.get("research") or {}).get("brief", "")
        feedback = state.get("feedback") or ""
        facts = analysis.get("facts", {})
        results = analysis.get("results", {})

        def mock() -> str:
            return render_report_md(prompt, facts, results, research_brief)[1]

        md = ctx.llm.text(
            SYSTEM,
            f"User request:\n{prompt}\n\nYour instruction:\n{subtask.instruction}\n\n"
            f"Research brief:\n{research_brief[:3000]}\n\n"
            f"Analysis findings:\n{analysis.get('findings_md', '')[:4000]}\n\n"
            f"Computed facts:\n{json.dumps(facts, default=str)[:5000]}\n\n"
            f"Data tables:\n{json.dumps(results, default=str)[:8000]}\n\n"
            + (f"Reviewer feedback to address:\n{feedback}\n" if feedback else ""),
            mock=mock,
        )
        title = next((ln.lstrip("# ").strip() for ln in md.splitlines() if ln.startswith("# ")), "Operations Report")
        ctx.log("report", f"Draft written ({len(md)} characters)" + (" after reviewer feedback" if feedback else ""),
                subtask=subtask)
        report = {"title": title[:240], "content_md": md}
        return AgentResult(update={"report": report}, summary=f"Draft report: {title}"[:300], output={"title": title})
