import os
from pathlib import Path

import pandas as pd
import snowflake.connector
from dotenv import load_dotenv
from snowflake.connector.pandas_tools import write_pandas

load_dotenv()
P = Path("data/processed")


def connect():
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"].strip(),
        user=os.environ["SNOWFLAKE_USER"].strip(),
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema=os.environ["SNOWFLAKE_SCHEMA"],
        role=os.environ.get("SNOWFLAKE_ROLE"),
    )

def run_sql_file(conn, path):
    text = Path(path).read_text()
    for stmt in text.split(";"):
        if stmt.strip():
            conn.cursor().execute(stmt)


def load(conn, df, table):
    df = df.copy()
    df.columns = [c.upper() for c in df.columns]
    ok, _, nrows, _ = write_pandas(conn, df, table, use_logical_type=True)
    print(f"{table}: loaded {nrows} rows (success={ok})")


def build_dim_date():
    dates = pd.date_range("2016-01-01", "2018-12-31", freq="D")
    d = pd.DataFrame({"full_date": dates})
    d["date_key"] = d["full_date"].dt.strftime("%Y%m%d").astype(int)
    d["year"] = d["full_date"].dt.year
    d["quarter"] = d["full_date"].dt.quarter
    d["month"] = d["full_date"].dt.month
    d["month_name"] = d["full_date"].dt.month_name()
    d["year_month"] = d["full_date"].dt.strftime("%Y-%m")
    d["day_of_week"] = d["full_date"].dt.day_name()
    d["is_weekend"] = d["full_date"].dt.dayofweek >= 5
    d["full_date"] = d["full_date"].dt.date
    return d[["date_key", "full_date", "year", "quarter", "month",
              "month_name", "year_month", "day_of_week", "is_weekend"]]


def main():
    conn = connect()
    run_sql_file(conn, "sql/01_create_schema.sql")
    print("Schema created.")

    customers = pd.read_csv(P / "customers.csv", dtype=str)
    products = pd.read_csv(P / "products.csv")
    sellers = pd.read_csv(P / "sellers.csv", dtype=str)
    items = pd.read_csv(P / "order_items.csv")
    orders = pd.read_csv(P / "orders.csv", parse_dates=[
        "order_purchase_timestamp", "order_delivered_customer_date",
        "order_estimated_delivery_date"])
    payments = pd.read_csv(P / "payments.csv")
    reviews = pd.read_csv(P / "reviews.csv")

    dim_customer = customers.drop_duplicates("customer_id")
    dim_product = products.drop_duplicates("product_id")
    dim_seller = sellers.drop_duplicates("seller_id")

    fact_orders = (
        orders.merge(payments, on="order_id", how="left")
        .merge(reviews, on="order_id", how="left")
    )
    fact_orders["order_date_key"] = (
        fact_orders["order_purchase_timestamp"].dt.strftime("%Y%m%d").astype("Int64")
    )
    fact_orders = fact_orders[[
        "order_id", "customer_id", "order_date_key", "order_status",
        "order_purchase_timestamp", "order_delivered_customer_date",
        "order_estimated_delivery_date", "delivery_days", "is_late",
        "review_score", "payment_value", "payment_type"]]

    fact_items = items[["order_id", "order_item_id", "product_id",
                        "seller_id", "price", "freight_value"]]

    load(conn, build_dim_date(), "DIM_DATE")
    load(conn, dim_customer, "DIM_CUSTOMER")
    load(conn, dim_product, "DIM_PRODUCT")
    load(conn, dim_seller, "DIM_SELLER")
    load(conn, fact_orders, "FACT_ORDERS")
    load(conn, fact_items, "FACT_ORDER_ITEMS")

    cur = conn.cursor()
    for t in ["DIM_DATE", "DIM_CUSTOMER", "DIM_PRODUCT", "DIM_SELLER",
              "FACT_ORDERS", "FACT_ORDER_ITEMS"]:
        cur.execute(f"SELECT COUNT(*) FROM {t}")
        print(t, "rows in Snowflake:", cur.fetchone()[0])
    conn.close()


if __name__ == "__main__":
    main()