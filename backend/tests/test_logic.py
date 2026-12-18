"""Pure-logic tests: no database, network or web framework required."""
import pytest

from app.logic import (
    analyze_results, extract_summary, heuristic_plan, mock_action_proposals, next_in_plan,
    normalize_plan, parse_json_loose, render_report_md, structural_issues,
)
from app.sql_guard import UnsafeSQL, validate_select


# ---------------- planning ----------------
def test_normalize_plan_adds_report_and_quality_and_orders():
    plan = normalize_plan([{"agent": "analyst"}, {"agent": "research"}])
    assert [s["agent"] for s in plan] == ["research", "analyst", "report", "quality"]


def test_normalize_plan_drops_unknown_and_duplicate_agents():
    plan = normalize_plan([{"agent": "hacker"}, {"agent": "analyst"}, {"agent": "analyst"}, "junk", None])
    assert [s["agent"] for s in plan] == ["analyst", "report", "quality"]


def test_normalize_plan_handles_garbage():
    assert [s["agent"] for s in normalize_plan(None)] == ["report", "quality"]
    assert [s["agent"] for s in normalize_plan("nope")] == ["report", "quality"]


def test_heuristic_plan_only_executes_when_asked():
    assert "execution" not in [s["agent"] for s in heuristic_plan("Analyze my monthly sales and suggest improvements")]
    assert "execution" in [s["agent"] for s in heuristic_plan("Analyze sales and flag the worst product")]


def test_next_in_plan_walks_the_order():
    plan = normalize_plan([{"agent": "research"}, {"agent": "analyst"}, {"agent": "execution"}])
    assert next_in_plan(None, plan) == "research"
    assert next_in_plan("research", plan) == "analyst"
    assert next_in_plan("analyst", plan) == "report"
    assert next_in_plan("report", plan) == "quality"
    assert next_in_plan("quality", plan) == "execution"
    assert next_in_plan("execution", plan) is None


def test_next_in_plan_skips_unplanned_agents():
    plan = normalize_plan([{"agent": "analyst"}])
    assert next_in_plan(None, plan) == "analyst"
    assert next_in_plan("analyst", plan) == "report"
    assert next_in_plan("quality", plan) is None


# ---------------- json parsing ----------------
def test_parse_json_loose():
    assert parse_json_loose('{"a": 1}') == {"a": 1}
    assert parse_json_loose('Sure!\n```json\n{"a": 1}\n```') == {"a": 1}
    with pytest.raises(ValueError):
        parse_json_loose("no json here")
    with pytest.raises(ValueError):
        parse_json_loose("[1, 2]")


# ---------------- analysis ----------------
def _results():
    return {
        "monthly": [
            {"month": "2026-10", "revenue": 100000, "profit": 30000, "units": 500},
            {"month": "2026-11", "revenue": 80000, "profit": 22000, "units": 400},
        ],
        "product": [
            {"product": "A", "revenue": 60000, "profit": 24000, "units": 100},
            {"product": "B", "revenue": 90000, "profit": 10000, "units": 300},
            {"product": "C", "revenue": 30000, "profit": 18000, "units": 100},
        ],
        "region": [
            {"region": "N", "revenue": 90000, "profit": 1, "units": 1},
            {"region": "S", "revenue": 80000, "profit": 1, "units": 1},
            {"region": "W", "revenue": 10000, "profit": 1, "units": 1},
        ],
        "product_month": [
            {"month": "2026-10", "product": "A", "revenue": 40000},
            {"month": "2026-11", "product": "A", "revenue": 20000},
            {"month": "2026-10", "product": "B", "revenue": 50000},
            {"month": "2026-11", "product": "B", "revenue": 50000},
        ],
    }


def test_analyze_results_finds_planted_problems():
    facts = analyze_results(_results())
    types = {p["type"] for p in facts["problems"]}
    assert {"revenue_decline", "low_margin", "product_decline", "weak_region"} <= types
    assert facts["metrics"]["revenue_change_pct"] == -20.0
    assert facts["metrics"]["biggest_decline_product"] == "A"
    assert facts["worst_product"] == "A"  # decline takes precedence over low margin
    assert facts["metrics"]["lowest_margin_product"] == "B"


def test_analyze_results_is_safe_on_empty_input():
    facts = analyze_results({})
    assert facts["problems"] == [] and facts["worst_product"] is None


def test_report_has_required_sections_and_passes_structural_check():
    facts = analyze_results(_results())
    title, md = render_report_md("Analyze monthly sales", facts, _results(), "brief")
    assert title.startswith("Operations Report")
    assert structural_issues(md) == []
    assert "| Month | Revenue | Profit | Units |" in md
    assert "$80,000" in md


def test_structural_issues_flags_bad_reports():
    issues = structural_issues("tiny")
    assert any("too short" in i for i in issues)
    assert any("Executive Summary" in i for i in issues)


def test_extract_summary():
    md = "# T\n\n## Executive summary\nRevenue fell.\nBadly.\n\n## Key findings\n- x"
    assert extract_summary(md) == "Revenue fell. Badly."


# ---------------- demo-mode action proposals ----------------
def test_action_proposals():
    facts = {"worst_product": "Nimbus Tablet"}
    acts = mock_action_proposals("Analyze sales, flag problem products and email me at boss@example.com", facts, "T")
    assert {a["action"] for a in acts} == {"flag_sales_records", "send_email"}
    assert mock_action_proposals("Just analyze sales", facts, "T") == []
    followup = mock_action_proposals("analyze and create a follow-up task", facts, "T")
    assert followup[0]["action"] == "create_followup_task"


# ---------------- SQL guard ----------------
@pytest.mark.parametrize("sql", [
    "SELECT month, SUM(revenue) FROM sales_records GROUP BY month",
    "select * from sales_records where product = 'A' limit 5;",
    "SELECT product FROM public.sales_records s",
    "SELECT * FROM (SELECT product, SUM(revenue) r FROM sales_records GROUP BY product) t",
])
def test_guard_allows_safe_selects(sql):
    out = validate_select(sql)
    assert out.lower().startswith("select") and "limit" in out.lower()


@pytest.mark.parametrize("sql", [
    "",
    "DROP TABLE sales_records",
    "DELETE FROM sales_records",
    "UPDATE sales_records SET units = 0",
    "SELECT 1; DROP TABLE users",
    "SELECT * FROM users",
    "SELECT * FROM sales_records JOIN users ON 1=1",
    "SELECT * FROM sales_records -- comment",
    "SELECT * FROM sales_records /* x */",
    "SELECT * INTO evil FROM sales_records",
    "SELECT * FROM pg_catalog.pg_user",
    "SELECT * FROM information_schema.tables",
    "WITH x AS (DELETE FROM sales_records RETURNING *) SELECT * FROM x",
    "SELECT 1",
])
def test_guard_blocks_unsafe_queries(sql):
    with pytest.raises(UnsafeSQL):
        validate_select(sql)


def test_guard_keeps_existing_limit():
    assert validate_select("SELECT * FROM sales_records LIMIT 5").lower().count("limit") == 1
