import json

from ..db_tools import run_readonly
from ..logic import analyze_results, jsonable, render_findings_md
from ..sql_guard import UnsafeSQL, validate_select
from .base import AgentResult, BaseAgent

SCHEMA_DOC = (
    "Table sales_records(id, sale_date DATE, month TEXT 'YYYY-MM', product TEXT, region TEXT, units INT, "
    "unit_price FLOAT, revenue FLOAT, cost FLOAT, flagged BOOL, flag_reason TEXT). "
    "One row per product, region and month. profit = revenue - cost."
)

# Always executed: the deterministic fact-finding below relies on these names.
DEFAULT_QUERIES = [
    {"name": "monthly", "purpose": "Revenue, profit and units per month",
     "sql": "SELECT month, SUM(revenue) AS revenue, SUM(revenue - cost) AS profit, SUM(units) AS units "
            "FROM sales_records GROUP BY month ORDER BY month"},
    {"name": "product", "purpose": "Revenue, profit and units per product",
     "sql": "SELECT product, SUM(revenue) AS revenue, SUM(revenue - cost) AS profit, SUM(units) AS units "
            "FROM sales_records GROUP BY product ORDER BY revenue DESC"},
    {"name": "region", "purpose": "Revenue, profit and units per region",
     "sql": "SELECT region, SUM(revenue) AS revenue, SUM(revenue - cost) AS profit, SUM(units) AS units "
            "FROM sales_records GROUP BY region ORDER BY revenue DESC"},
    {"name": "product_month", "purpose": "Revenue per product per month (trend detection)",
     "sql": "SELECT month, product, SUM(revenue) AS revenue FROM sales_records "
            "GROUP BY month, product ORDER BY month, product"},
]

PLAN_SYSTEM = f"""You are the Data Analyst Agent. The following standard queries always run: monthly, product, region, product_month.
Propose up to 3 EXTRA read-only SQL queries that help answer the user's request.
Database schema: {SCHEMA_DOC}
Rules: a single SELECT statement, only the sales_records table, no comments, no semicolons.
Return JSON: {{"queries": [{{"name": "short_snake_case", "purpose": "...", "sql": "SELECT ..."}}]}} (empty list if none needed)."""

INTERPRET_SYSTEM = """You are the Data Analyst Agent. Using ONLY the query results and computed facts provided, write a concise
analysis in Markdown: key trends, the problems you can substantiate, and likely causes worth investigating.
Quote exact figures from the data; never invent numbers. Say so explicitly if the data cannot answer something."""


class AnalystAgent(BaseAgent):
    key = "analyst"
    name = "Data Analyst Agent"
    description = "Runs read-only SQL analysis on the company database and computes metrics and problems."

    def run(self, ctx, subtask, state):
        prompt = state["prompt"]
        research = (state.get("research") or {}).get("brief", "")

        extra = ctx.llm.json(
            PLAN_SYSTEM,
            f"User request:\n{prompt}\n\nYour instruction:\n{subtask.instruction}\n\nResearch brief:\n{research[:3000]}",
            mock=lambda: {"queries": []},
        ).get("queries", [])

        queries = list(DEFAULT_QUERIES)
        taken = {q["name"] for q in queries}
        for q in extra[:3] if isinstance(extra, list) else []:
            if not isinstance(q, dict):
                continue
            name = str(q.get("name", "extra")).strip().lower().replace(" ", "_")[:40] or "extra"
            if name in taken:
                name = f"{name}_x"
            try:
                validate_select(q.get("sql", ""))
            except UnsafeSQL as exc:
                ctx.log("analyst", f"Rejected unsafe query '{name}': {exc}", level="warning", subtask=subtask)
                continue
            taken.add(name)
            queries.append({"name": name, "purpose": str(q.get("purpose", ""))[:200], "sql": q["sql"]})

        results: dict[str, list[dict]] = {}
        executed = []
        for q in queries:
            try:
                rows = jsonable(run_readonly(q["sql"]))
                results[q["name"]] = rows
                executed.append({**q, "rows": len(rows)})
                ctx.log("analyst", f"Query '{q['name']}' returned {len(rows)} row(s)", subtask=subtask)
            except Exception as exc:  # noqa: BLE001 - a bad query must not kill the whole analysis
                executed.append({**q, "error": str(exc)[:300]})
                ctx.log("analyst", f"Query '{q['name']}' failed: {exc}", level="warning", subtask=subtask)

        if not any(results.values()):
            raise RuntimeError("No data was returned by the analysis queries (is the sales_records table empty?)")

        facts = analyze_results(results)
        digest = {name: rows[:60] for name, rows in results.items()}
        findings = ctx.llm.text(
            INTERPRET_SYSTEM,
            f"User request:\n{prompt}\n\nComputed facts:\n{json.dumps(facts, default=str)[:6000]}\n\n"
            f"Query results:\n{json.dumps(digest, default=str)[:12000]}",
            mock=lambda: render_findings_md(facts),
        )
        analysis = {"queries": executed, "facts": facts, "findings_md": findings, "results": digest}
        n = len(facts["problems"])
        return AgentResult(
            update={"analysis": analysis},
            summary=f"Ran {len(results)} queries; found {n} problem(s). " + "; ".join(facts["highlights"][:2]),
            output={"queries": executed, "facts": facts, "findings_md": findings},
        )
