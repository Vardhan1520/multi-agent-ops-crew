from ..logic import heuristic_plan, normalize_plan
from .base import AgentResult, BaseAgent

SYSTEM = """You are the Manager Agent of an AI operations crew. Read the user's request and decide which specialist agents are needed.

Available specialists:
- research: gathers background, KPIs and lessons from earlier reports (no internet access).
- analyst: runs read-only SQL analysis on the company database (table: sales_records) and computes metrics.
- report: writes the final report (ALWAYS include).
- quality: reviews the report for accuracy (ALWAYS include).
- execution: performs operational actions (flag records, send email, create a follow-up task). Include it ONLY if the user explicitly asks for an action to be carried out.

Return JSON: {"plan": [{"agent": "<name>", "instruction": "<specific instruction for that agent>"}]}.
Write each instruction so the specialist can act on it without seeing the others."""


class ManagerAgent(BaseAgent):
    key = "manager"
    name = "Manager Agent"
    description = "Understands the request, builds a plan and delegates work to the specialist agents."

    def run(self, ctx, subtask, state):
        prompt = state["prompt"]
        raw = ctx.llm.json(SYSTEM, f"User request:\n{prompt}", mock=lambda: {"plan": heuristic_plan(prompt)})
        plan = normalize_plan(raw.get("plan"), prompt)

        ctx.task.plan = plan
        ctx.db.commit()

        for step in plan:
            ctx.new_subtask(step["agent"], step["instruction"])
            ctx.say("manager", step["agent"], step["instruction"], kind="instruction")
        chain = " → ".join(s["agent"] for s in plan)
        ctx.log("manager", f"Plan created: {chain}", subtask=subtask)
        return AgentResult(update={"plan": plan}, summary=f"Plan: {chain}")
