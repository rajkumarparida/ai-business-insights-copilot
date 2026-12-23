import os

import pandas as pd
import snowflake.connector
from dotenv import load_dotenv
from snowflake.connector.pandas_tools import write_pandas

load_dotenv()


def connect(role=None):
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"].strip(),
        user=os.environ["SNOWFLAKE_USER"].strip(),
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema=os.environ["SNOWFLAKE_SCHEMA"],
        role=role or os.environ.get("SNOWFLAKE_ROLE"),
    )


def query(sql: str, role=None) -> pd.DataFrame:
    conn = connect(role)
    try:
        cur = conn.cursor()
        cur.execute(sql)
        df = cur.fetch_pandas_all()
    finally:
        conn.close()
    df.columns = [c.lower() for c in df.columns]
    return df

def write_table(df: pd.DataFrame, table: str) -> None:
    df = df.copy()
    df.columns = [c.upper() for c in df.columns]
    conn = connect()
    try:
        write_pandas(conn, df, table, auto_create_table=True,
                     overwrite=True, use_logical_type=True)
    finally:
        conn.close()
    print(f"Saved {len(df)} rows to Snowflake table {table}")