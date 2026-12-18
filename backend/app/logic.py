"""Pure, dependency-free helpers shared by the agents.

Nothing in here touches the database or the network, so everything is unit-testable.
It also contains the deterministic "demo mode" behaviour that is used when no
OPENAI_API_KEY is configured.
"""
import json
import re
from typing import Any

# Canonical execution order of the specialist agents (the manager always runs first).
ORDER = ["research", "analyst", "report", "quality", "execution"]
AGENT_KEYS = ["manager"] + ORDER

DEFAULT_INSTRUCTIONS = {
    "research": "Gather background, relevant KPIs and lessons from earlier reports that matter for this request.",
    "analyst": "Query the sales database (read-only) and compute the metrics needed to answer the request.",
    "report": "Write a clear, well-structured report from the research and the analysis.",
    "quality": "Review the report for accuracy, completeness and clarity before it is delivered.",
    "execution": "Carry out the operational actions the user asked for, requesting human approval where required.",
}

EXECUTION_KEYWORDS = (
    "flag", "email", "e-mail", "send", "follow-up", "follow up", "followup",
    "create a task", "create task", "notify", "execute", "perform", "apply",
)

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def jsonable(value: Any) -> Any:
    """Round-trip through JSON so Decimal/date/etc. become plain JSON types."""
    return json.loads(json.dumps(value, default=str))


def parse_json_loose(text: str) -> dict:
    """Parse a JSON object from model output, tolerating code fences / extra prose."""
    text = (text or "").strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("Model did not return JSON")
        obj = json.loads(text[start : end + 1])
    if not isinstance(obj, dict):
        raise ValueError("Model returned JSON that is not an object")
    return obj


# ----------------------------------------------------------------------------
# Planning
# ----------------------------------------------------------------------------
def heuristic_plan(prompt: str) -> list[dict]:
    p = prompt.lower()
    steps = ["research", "analyst", "report", "quality"]
    if any(k in p for k in EXECUTION_KEYWORDS):
        steps.append("execution")
    return [{"agent": a, "instruction": DEFAULT_INSTRUCTIONS[a]} for a in steps]


def normalize_plan(raw_plan: Any, prompt: str = "") -> list[dict]:
    """Validate a plan from the LLM: known agents only, no duplicates, report+quality always present."""
    seen: set[str] = set()
    out: list[dict] = []
    for step in raw_plan if isinstance(raw_plan, list) else []:
        if not isinstance(step, dict):
            continue
        agent = str(step.get("agent", "")).strip().lower()
        if agent not in ORDER or agent in seen:
            continue
        seen.add(agent)
        instruction = str(step.get("instruction") or DEFAULT_INSTRUCTIONS[agent])[:1000]
        out.append({"agent": agent, "instruction": instruction})
    for must in ("report", "quality"):
        if must not in seen:
            out.append({"agent": must, "instruction": DEFAULT_INSTRUCTIONS[must]})
    out.sort(key=lambda s: ORDER.index(s["agent"]))
    return out


def next_in_plan(current: str | None, plan: list[dict]) -> str | None:
    """Next planned agent after `current` (None = start). Returns None at the end."""
    wanted = {s["agent"] for s in plan or []}
    start = ORDER.index(current) + 1 if current in ORDER else 0
    for key in ORDER[start:]:
        if key in wanted:
            return key
    return None


# ----------------------------------------------------------------------------
# Number formatting
# ----------------------------------------------------------------------------
def _f(x: Any) -> float:
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


def money(x: float) -> str:
    return f"${x:,.0f}"


def pct(x: float, signed: bool = True) -> str:
    return f"{x:+.1f}%" if signed else f"{x:.1f}%"


def _pct_change(new: float, old: float) -> float | None:
    return None if not old else (new - old) / old * 100.0


# ----------------------------------------------------------------------------
# Deterministic analysis (used for facts in both modes, narrative in demo mode)
# ----------------------------------------------------------------------------
def analyze_results(results: dict[str, list[dict]]) -> dict:
    """Derive facts/problems from the standard query results.

    Expected keys (all optional): monthly, product, region, product_month.
    """
    facts: dict[str, Any] = {"metrics": {}, "problems": [], "highlights": [], "worst_product": None}
    m = facts["metrics"]

    monthly = sorted(results.get("monthly") or [], key=lambda r: str(r.get("month")))
    overall_margin = None
    if monthly:
        total_rev = sum(_f(r.get("revenue")) for r in monthly)
        total_profit = sum(_f(r.get("profit")) for r in monthly)
        overall_margin = total_profit / total_rev * 100 if total_rev else None
        m.update(
            total_revenue=round(total_rev, 2),
            total_profit=round(total_profit, 2),
            overall_margin_pct=round(overall_margin, 1) if overall_margin is not None else None,
            first_month=monthly[0]["month"],
            last_month=monthly[-1]["month"],
        )
        if len(monthly) >= 2:
            last, prev = monthly[-1], monthly[-2]
            change = _pct_change(_f(last["revenue"]), _f(prev["revenue"]))
            m.update(
                latest_month=last["month"],
                latest_revenue=round(_f(last["revenue"]), 2),
                previous_month=prev["month"],
                previous_revenue=round(_f(prev["revenue"]), 2),
                revenue_change_pct=round(change, 1) if change is not None else None,
            )
            if change is not None:
                facts["highlights"].append(
                    f"Revenue in {last['month']} was {money(_f(last['revenue']))} "
                    f"({pct(change)} vs {prev['month']})."
                )
                if change <= -5:
                    facts["problems"].append({
                        "type": "revenue_decline",
                        "text": f"Total revenue fell {abs(change):.1f}% month over month "
                                f"({money(_f(prev['revenue']))} in {prev['month']} to "
                                f"{money(_f(last['revenue']))} in {last['month']}).",
                        "recommendation": "Run a root-cause review of the revenue drop and set a recovery target for next month.",
                    })

    products = results.get("product") or []
    if products:
        rows = []
        for r in products:
            rev, prof = _f(r.get("revenue")), _f(r.get("profit"))
            rows.append((r.get("product"), rev, prof, prof / rev * 100 if rev else 0.0))
        top = max(rows, key=lambda t: t[1])
        m["top_product"] = top[0]
        m["top_product_revenue"] = round(top[1], 2)
        facts["highlights"].append(f"Top product by revenue: {top[0]} ({money(top[1])}).")
        if overall_margin is None:
            tr, tp = sum(t[1] for t in rows), sum(t[2] for t in rows)
            overall_margin = tp / tr * 100 if tr else None
        lowest = min(rows, key=lambda t: t[3])
        m["lowest_margin_product"] = lowest[0]
        m["lowest_margin_pct"] = round(lowest[3], 1)
        if overall_margin is not None and lowest[3] < overall_margin - 8:
            facts["problems"].append({
                "type": "low_margin",
                "text": f"{lowest[0]} has a profit margin of only {lowest[3]:.1f}% versus "
                        f"{overall_margin:.1f}% overall.",
                "recommendation": f"Review pricing and supplier costs for {lowest[0]}; consider a price increase or cost renegotiation.",
            })
            facts["worst_product"] = lowest[0]

    pm: dict[str, dict[str, float]] = {}
    for r in results.get("product_month") or []:
        pm.setdefault(str(r.get("product")), {})[str(r.get("month"))] = _f(r.get("revenue"))
    decliners = []
    for product, by_month in pm.items():
        months = sorted(by_month)
        if len(months) >= 2:
            change = _pct_change(by_month[months[-1]], by_month[months[-2]])
            if change is not None and change <= -10:
                decliners.append((product, change, months[-2], months[-1]))
    decliners.sort(key=lambda t: t[1])
    for product, change, prev_m, last_m in decliners:
        facts["problems"].append({
            "type": "product_decline",
            "text": f"{product} revenue dropped {abs(change):.1f}% between {prev_m} and {last_m}.",
            "recommendation": f"Investigate the {product} decline (stock-outs, pricing, competitor activity) and agree a recovery plan.",
        })
    if decliners:
        facts["worst_product"] = decliners[0][0]
        m["biggest_decline_product"] = decliners[0][0]
        m["biggest_decline_pct"] = round(decliners[0][1], 1)

    regions = results.get("region") or []
    if len(regions) >= 3:
        revs = [(r.get("region"), _f(r.get("revenue"))) for r in regions]
        mean = sum(v for _, v in revs) / len(revs)
        weakest = min(revs, key=lambda t: t[1])
        m["weakest_region"] = weakest[0]
        m["weakest_region_revenue"] = round(weakest[1], 2)
        if mean and weakest[1] < 0.5 * mean:
            facts["problems"].append({
                "type": "weak_region",
                "text": f"{weakest[0]} generates {money(weakest[1])}, less than half the regional average of {money(mean)}.",
                "recommendation": f"Assess sales coverage and demand in {weakest[0]} and set a regional growth plan.",
            })
    return facts


def render_findings_md(facts: dict) -> str:
    lines = ["### Highlights"]
    lines += [f"- {h}" for h in facts.get("highlights", [])] or ["- No highlights could be computed."]
    lines.append("")
    lines.append("### Problems detected")
    probs = facts.get("problems", [])
    lines += [f"- {p['text']}" for p in probs] or ["- No significant problems detected in the data."]
    return "\n".join(lines)


def _table(rows: list[dict], cols: list[tuple[str, str, str]]) -> str:
    """cols = (key, header, kind) where kind is text|money|int."""
    head = "| " + " | ".join(c[1] for c in cols) + " |"
    sep = "| " + " | ".join("---" for _ in cols) + " |"
    body = []
    for r in rows:
        cells = []
        for key, _, kind in cols:
            v = r.get(key)
            cells.append(money(_f(v)) if kind == "money" else f"{int(_f(v)):,}" if kind == "int" else str(v))
        body.append("| " + " | ".join(cells) + " |")
    return "\n".join([head, sep, *body])


def render_report_md(prompt: str, facts: dict, results: dict, research_brief: str) -> tuple[str, str]:
    """Demo-mode report. Returns (title, markdown)."""
    short = re.sub(r"\s+", " ", prompt).strip()
    title = "Operations Report: " + (short[:70] + ("…" if len(short) > 70 else ""))
    m = facts.get("metrics", {})
    probs = facts.get("problems", [])

    summary = []
    if m.get("total_revenue") is not None:
        summary.append(
            f"Between {m.get('first_month')} and {m.get('last_month')} the business generated "
            f"{money(m['total_revenue'])} in revenue and {money(m['total_profit'])} in profit "
            f"(overall margin {m.get('overall_margin_pct')}%)."
        )
    if m.get("revenue_change_pct") is not None:
        summary.append(
            f"Revenue in {m['latest_month']} changed {pct(m['revenue_change_pct'])} versus {m['previous_month']}."
        )
    summary.append(
        f"{len(probs)} issue(s) were identified that need attention." if probs
        else "No significant problems were identified in the data."
    )

    parts = [f"# {title}", "", "## Executive summary", " ".join(summary), "", "## Key findings"]
    parts += [f"- {h}" for h in facts.get("highlights", [])] or ["- Not enough data to compute highlights."]
    if results.get("monthly"):
        parts += ["", "**Monthly performance**", "", _table(
            sorted(results["monthly"], key=lambda r: str(r.get("month"))),
            [("month", "Month", "text"), ("revenue", "Revenue", "money"), ("profit", "Profit", "money"), ("units", "Units", "int")],
        )]
    if results.get("product"):
        parts += ["", "**Performance by product**", "", _table(
            results["product"],
            [("product", "Product", "text"), ("revenue", "Revenue", "money"), ("profit", "Profit", "money"), ("units", "Units", "int")],
        )]
    parts += ["", "## Problems identified"]
    parts += [f"{i}. {p['text']}" for i, p in enumerate(probs, 1)] or ["No significant problems were identified."]
    parts += ["", "## Recommendations"]
    recs = [p["recommendation"] for p in probs] or [
        "Keep monitoring monthly revenue, margin and regional mix; no corrective action is required right now."
    ]
    parts += [f"{i}. {r}" for i, r in enumerate(recs, 1)]
    parts += [
        "", "## Methodology and data notes",
        "Figures come from read-only SQL queries on the `sales_records` table. "
        "Percentages compare the two most recent months in the data. "
        "This report was generated in demo mode (no LLM configured), so the narrative is template-based.",
        "", "## Research context", research_brief.strip() or "_No research notes._",
    ]
    return title, "\n".join(parts)


def mock_research_brief(prompt: str, hits: list[dict]) -> str:
    lines = [
        "**What the request needs:** a data-backed view of performance, the main problems, and concrete improvements.",
        "",
        "**KPIs to consider:** revenue and month-over-month growth, profit margin, units sold, "
        "product mix, regional mix.",
        "",
        "**Common drivers of a revenue drop:** seasonality, stock-outs, pricing or discount changes, "
        "channel or regional issues, and demand shifts for a single product.",
        "",
    ]
    if hits:
        lines.append(f"**Earlier reports in the knowledge base:** {len(hits)} relevant document(s) found "
                     f"({', '.join(h['id'] for h in hits)}).")
    else:
        lines.append("**Earlier reports in the knowledge base:** none relevant yet.")
    return "\n".join(lines)


def mock_action_proposals(prompt: str, facts: dict, title: str) -> list[dict]:
    p = prompt.lower()
    out: list[dict] = []
    if any(k in p for k in ("follow-up", "follow up", "followup", "create a task", "create task")):
        out.append({
            "action": "create_followup_task",
            "params": {
                "title": f"Follow up: {title}"[:200],
                "prompt": "Review progress on the recommendations from the previous report and re-check the key metrics.",
            },
            "reason": "You asked for a follow-up task.",
        })
    worst = facts.get("worst_product")
    if "flag" in p and worst:
        out.append({
            "action": "flag_sales_records",
            "params": {"product": worst, "reason": "Flagged by Ops Crew: underperforming product"},
            "reason": f"You asked to flag problem records; {worst} is the weakest product in the analysis.",
        })
    match = EMAIL_RE.search(prompt)
    if match and any(k in p for k in ("email", "e-mail", "send")):
        out.append({
            "action": "send_email",
            "params": {"to": match.group(0), "subject": f"Ops Crew report: {title}"[:200], "body": "{{report}}"},
            "reason": f"You asked to send the report to {match.group(0)}.",
        })
    return out


# ----------------------------------------------------------------------------
# Report quality checks / summaries
# ----------------------------------------------------------------------------
REQUIRED_SECTIONS = ("executive summary", "key findings", "recommendations")


def structural_issues(md: str) -> list[str]:
    issues: list[str] = []
    low = (md or "").lower()
    if len(low.strip()) < 400:
        issues.append("The report is too short to be useful.")
    for section in REQUIRED_SECTIONS:
        if section not in low:
            issues.append(f"Missing section: {section.title()}.")
    return issues


def extract_summary(md: str, max_len: int = 600) -> str:
    match = re.search(r"##\s*Executive summary\s*\n+(.+?)(?:\n##|\Z)", md or "", re.IGNORECASE | re.DOTALL)
    text = (match.group(1) if match else (md or "")).strip()
    text = re.sub(r"\s+", " ", text)
    return text[:max_len]
