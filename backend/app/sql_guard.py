"""Validation for SQL that an LLM wants to run against the company database.

Defence in depth: this guard rejects anything but a single read-only SELECT over
allow-listed tables, and the query is *also* executed inside a READ ONLY transaction
(see db_tools.run_readonly).
"""
import re

ALLOWED_TABLES = {"sales_records"}

_FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|truncate|grant|revoke|copy|call|execute|"
    r"merge|into|vacuum|attach|pragma|set|show|listen|notify|lock)\b"
    r"|\bpg_\w+|\binformation_schema\b",
    re.IGNORECASE,
)
_TABLE_REF = re.compile(r'\b(?:from|join)\s+([a-zA-Z_][\w."]*)', re.IGNORECASE)


class UnsafeSQL(ValueError):
    pass


def validate_select(sql: str, allowed: set[str] | None = None, default_limit: int = 500) -> str:
    """Return a safe version of `sql` or raise UnsafeSQL."""
    allowed = allowed or ALLOWED_TABLES
    if not isinstance(sql, str) or not sql.strip():
        raise UnsafeSQL("Empty query")

    s = sql.strip().rstrip(";").strip()
    if ";" in s:
        raise UnsafeSQL("Multiple statements are not allowed")
    if "--" in s or "/*" in s or "*/" in s:
        raise UnsafeSQL("SQL comments are not allowed")
    if not re.match(r"^select\b", s, re.IGNORECASE):
        raise UnsafeSQL("Only SELECT statements are allowed")

    bad = _FORBIDDEN.search(s)
    if bad:
        raise UnsafeSQL(f"Forbidden keyword or object: {bad.group(0)}")

    tables = {t.strip('"').split(".")[-1].lower() for t in _TABLE_REF.findall(s)}
    if not tables:
        raise UnsafeSQL("Query must read from an allowed table")
    not_allowed = tables - allowed
    if not_allowed:
        raise UnsafeSQL(f"Table not allowed: {', '.join(sorted(not_allowed))}")

    if not re.search(r"\blimit\b", s, re.IGNORECASE):
        s = f"{s} LIMIT {default_limit}"
    return s
