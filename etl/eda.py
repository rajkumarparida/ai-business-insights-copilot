from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

P = Path("data/processed")
OUT = Path("docs/screenshots")
OUT.mkdir(parents=True, exist_ok=True)
sns.set_theme(style="whitegrid")

orders = pd.read_csv(P / "orders.csv", parse_dates=["order_purchase_timestamp"])
items = pd.read_csv(P / "order_items.csv")
products = pd.read_csv(P / "products.csv")
reviews = pd.read_csv(P / "reviews.csv")
customers = pd.read_csv(P / "customers.csv")

# Delivered orders only, in the period with full data
delivered = orders[orders["order_status"] == "delivered"].copy()
delivered = delivered[
    (delivered["order_month"] >= "2017-01") & (delivered["order_month"] <= "2018-08")
]

# Revenue per order = sum of item prices
rev = items.groupby("order_id", as_index=False)["price"].sum()
df = delivered.merge(rev, on="order_id", how="left")

# 1. Monthly revenue
monthly = df.groupby("order_month", as_index=False)["price"].sum()
plt.figure(figsize=(10, 4))
sns.lineplot(data=monthly, x="order_month", y="price", marker="o")
plt.xticks(rotation=60)
plt.title("Monthly Revenue (Delivered Orders)")
plt.ylabel("Revenue")
plt.tight_layout()
plt.savefig(OUT / "01_monthly_revenue.png", dpi=150)
plt.close()

# 2. Top 10 categories by revenue
cat = (
    items.merge(products, on="product_id")
    .merge(delivered[["order_id"]], on="order_id")
    .groupby("category", as_index=False)["price"].sum()
    .sort_values("price", ascending=False).head(10)
)
plt.figure(figsize=(9, 5))
sns.barplot(data=cat, y="category", x="price", color="#2a7fba")
plt.title("Top 10 Categories by Revenue")
plt.tight_layout()
plt.savefig(OUT / "02_top_categories.png", dpi=150)
plt.close()

# 3. Revenue by state
state = (
    df.merge(customers[["customer_id", "customer_state"]], on="customer_id")
    .groupby("customer_state", as_index=False)["price"].sum()
    .sort_values("price", ascending=False).head(10)
)
plt.figure(figsize=(9, 4))
sns.barplot(data=state, x="customer_state", y="price", color="#e07b39")
plt.title("Top 10 States by Revenue")
plt.tight_layout()
plt.savefig(OUT / "03_revenue_by_state.png", dpi=150)
plt.close()

# 4. Review score distribution
rv = df.merge(reviews, on="order_id")
plt.figure(figsize=(6, 4))
sns.countplot(data=rv, x="review_score", color="#5a9e6f")
plt.title("Review Score Distribution")
plt.tight_layout()
plt.savefig(OUT / "04_review_scores.png", dpi=150)
plt.close()

# 5. Late delivery vs review score
late = rv.dropna(subset=["is_late"])
print("\n--- Key numbers ---")
print("Delivered orders analysed:", len(df))
print("Total revenue:", round(df["price"].sum(), 2))
print("Average order value:", round(df["price"].mean(), 2))
print("Late delivery rate: {:.1%}".format(late["is_late"].mean()))
print("Avg review (on time):", round(late[late["is_late"] == 0]["review_score"].mean(), 2))
print("Avg review (late):   ", round(late[late["is_late"] == 1]["review_score"].mean(), 2))
print("Average delivery days:", round(df["delivery_days"].mean(), 1))
print("\nCharts saved to", OUT.resolve())