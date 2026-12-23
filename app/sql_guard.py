import sqlglot
from sqlglot import exp

ALLOWED_TABLES = {
    "FACT_ORDERS", "FACT_ORDER_ITEMS", "DIM_CUSTOMER", "DIM_PRODUCT",
    "DIM_SELLER", "DIM_DATE", "FORECAST_REVENUE", "REVENUE_ANOMALIES",
}
MAX_ROWS = 1000

_FORBIDDEN = tuple(
    getattr(exp, n)
    for n in ["Insert", "Update", "Delete", "Drop", "Create", "Merge",
              "Command", "Alter", "AlterTable", "TruncateTable"]
    if hasattr(exp, n)
)


class UnsafeSQL(Exception):
    pass


def validate_sql(sql: str) -> str:
    """Return a safe, row-limited version of the query or raise UnsafeSQL."""
    sql = sql.strip().rstrip(";").strip()
    if not sql:
        raise UnsafeSQL("Empty query.")
    try:
        statements = [s for s in sqlglot.parse(sql, read="snowflake") if s is not None]
    except sqlglot.errors.SqlglotError as e:
        raise UnsafeSQL(f"Could not parse the SQL: {e}")

    if len(statements) != 1:
        raise UnsafeSQL("Only one statement is allowed.")
    tree = statements[0]
    if not isinstance(tree, exp.Select):
        raise UnsafeSQL("Only SELECT queries are allowed.")
    if any(True for _ in tree.find_all(*_FORBIDDEN)):
        raise UnsafeSQL("Data-changing statements are not allowed.")

    cte_names = {c.alias_or_name.upper() for c in tree.find_all(exp.CTE)}
    for t in tree.find_all(exp.Table):
        name = t.name.upper()
        if name in cte_names:
            continue
        if name not in ALLOWED_TABLES:
            raise UnsafeSQL(f"Table not allowed: {t.name}")
        if t.db and t.db.upper() != "ANALYTICS":
            raise UnsafeSQL(f"Schema not allowed: {t.db}")
        if t.catalog and t.catalog.upper() != "OLIST_DB":
            raise UnsafeSQL(f"Database not allowed: {t.catalog}")

    return f"SELECT * FROM ({tree.sql(dialect='snowflake')}) LIMIT {MAX_ROWS}"