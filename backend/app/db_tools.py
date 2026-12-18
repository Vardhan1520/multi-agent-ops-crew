from sqlalchemy import text

from .database import engine
from .sql_guard import validate_select


def run_readonly(sql: str, max_rows: int = 200) -> list[dict]:
    """Validate and execute an LLM-written query in a read-only transaction on its own connection."""
    safe_sql = validate_select(sql)
    with engine.connect() as conn:
        if engine.dialect.name == "postgresql":
            conn.execute(text("SET TRANSACTION READ ONLY"))
            conn.execute(text("SET LOCAL statement_timeout = 5000"))
        result = conn.execute(text(safe_sql))
        rows = [dict(r._mapping) for r in result.fetchmany(max_rows)]
        conn.rollback()
    return rows
