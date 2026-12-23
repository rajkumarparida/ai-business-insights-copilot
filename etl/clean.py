from pathlib import Path
import pandas as pd

RAW = Path("data/raw")
OUT = Path("data/processed")
OUT.mkdir(parents=True, exist_ok=True)


def load(name):
    return pd.read_csv(RAW / f"{name}.csv")


def report(title, df):
    print(f"\n=== {title} ===")
    print("Shape:", df.shape)
    nulls = df.isnull().sum()
    nulls = nulls[nulls > 0]
    print("Nulls:", nulls.to_dict() if len(nulls) else "none")
    print("Duplicate rows:", df.duplicated().sum())


def main():
    customers = load("olist_customers_dataset")
    orders = load("olist_orders_dataset")
    items = load("olist_order_items_dataset")
    payments = load("olist_order_payments_dataset")
    reviews = load("olist_order_reviews_dataset")
    products = load("olist_products_dataset")
    sellers = load("olist_sellers_dataset")
    translation = load("product_category_name_translation")

    # ---- Orders: parse dates, add useful columns ----
    date_cols = [
        "order_purchase_timestamp", "order_approved_at",
        "order_delivered_carrier_date", "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ]
    for c in date_cols:
        orders[c] = pd.to_datetime(orders[c], errors="coerce")

    orders["order_month"] = orders["order_purchase_timestamp"].dt.to_period("M").astype(str)
    orders["delivery_days"] = (
        orders["order_delivered_customer_date"] - orders["order_purchase_timestamp"]
    ).dt.days
    orders["is_late"] = (
    orders["order_delivered_customer_date"] > orders["order_estimated_delivery_date"]
    ).astype("Int64")
    orders.loc[orders["order_delivered_customer_date"].isna(), "is_late"] = pd.NA

    # ---- Items: parse date ----
    items["shipping_limit_date"] = pd.to_datetime(items["shipping_limit_date"], errors="coerce")

    # ---- Reviews: keep one review per order (latest) ----
    reviews["review_creation_date"] = pd.to_datetime(reviews["review_creation_date"], errors="coerce")
    reviews = (
        reviews.sort_values("review_creation_date")
        .drop_duplicates(subset="order_id", keep="last")
        [["order_id", "review_score"]]
    )

    # ---- Products: fix misspelled columns, English category names ----
    products = products.rename(columns={
        "product_name_lenght": "product_name_length",
        "product_description_lenght": "product_description_length",
    })
    products = products.merge(translation, on="product_category_name", how="left")
    products["product_category_name_english"] = (
        products["product_category_name_english"]
        .fillna(products["product_category_name"])
        .fillna("unknown")
    )
    products = products[["product_id", "product_category_name_english"]]
    products = products.rename(columns={"product_category_name_english": "category"})

    # ---- Payments: total per order ----
    payments_per_order = (
        payments.groupby("order_id", as_index=False)
        .agg(payment_value=("payment_value", "sum"),
             payment_type=("payment_type", "first"))
    )

    # ---- Quality report ----
    for title, df in [("customers", customers), ("orders", orders), ("items", items),
                      ("payments", payments), ("reviews", reviews),
                      ("products", products), ("sellers", sellers)]:
        report(title, df)

    # ---- Remove exact duplicates ----
    customers = customers.drop_duplicates()
    sellers = sellers.drop_duplicates()
    items = items.drop_duplicates()

    # ---- Save cleaned tables ----
    customers.to_csv(OUT / "customers.csv", index=False)
    sellers.to_csv(OUT / "sellers.csv", index=False)
    products.to_csv(OUT / "products.csv", index=False)
    orders.to_csv(OUT / "orders.csv", index=False)
    items.to_csv(OUT / "order_items.csv", index=False)
    payments_per_order.to_csv(OUT / "payments.csv", index=False)
    reviews.to_csv(OUT / "reviews.csv", index=False)

    print("\nDone. Cleaned files saved to", OUT.resolve())


if __name__ == "__main__":
    main()