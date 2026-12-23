from app.sql_guard import UnsafeSQL, validate_sql


def blocked(sql):
    try:
        validate_sql(sql)
    except UnsafeSQL:
        return True
    return False


assert blocked("DROP TABLE FACT_ORDERS")
assert blocked("DELETE FROM FACT_ORDERS")
assert blocked("SELECT 1; DROP TABLE FACT_ORDERS")
assert blocked("SELECT * FROM INFORMATION_SCHEMA.TABLES")
assert blocked("SELECT * FROM SOME_OTHER_TABLE")
assert not blocked("SELECT COUNT(*) FROM FACT_ORDERS")
assert not blocked("WITH x AS (SELECT * FROM DIM_DATE) SELECT * FROM x")
print("All SQL guard tests passed.")