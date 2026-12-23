from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from db import query, write_table

OUT = Path("docs/screenshots")
OUT.mkdir(parents=True, exist_ok=True)
Path("data/processed").mkdir(parents=True, exist_ok=True)

SQL = """
SELECT d.YEAR_MONTH AS YEAR_MONTH, SUM(i.PRICE) AS REVENUE
FROM FACT_ORDERS o
JOIN FACT_ORDER_ITEMS i ON o.ORDER_ID = i.ORDER_ID
JOIN DIM_DATE d ON o.ORDER_DATE_KEY = d.DATE_KEY
WHERE o.ORDER_STATUS = 'delivered'
  AND d.YEAR_MONTH BETWEEN '2017-01' AND '2018-08'
GROUP BY d.YEAR_MONTH
ORDER BY d.YEAR_MONTH
"""

TEST_MONTHS = 3
HORIZON = 3


def mape(actual, forecast):
    actual, forecast = np.asarray(actual), np.asarray(forecast)
    return float(np.mean(np.abs((actual - forecast) / actual)) * 100)


def rmse(actual, forecast):
    actual, forecast = np.asarray(actual), np.asarray(forecast)
    return float(np.sqrt(np.mean((actual - forecast) ** 2)))


MODELS = {
    "Naive (last month)": lambda tr, n: np.repeat(tr.iloc[-1], n),
    "Average of last 3 months": lambda tr, n: np.repeat(tr.iloc[-3:].mean(), n),
    "Holt damped trend": lambda tr, n: ExponentialSmoothing(
        tr, trend="add", damped_trend=True, initialization_method="estimated"
    ).fit().forecast(n).values,
    "ARIMA(1,1,1)": lambda tr, n: ARIMA(tr, order=(1, 1, 1)).fit().forecast(n).values,
}


def main():
    df = query(SQL)
    s = pd.Series(
        df["revenue"].astype(float).values,
        index=pd.to_datetime(df["year_month"] + "-01"),
    ).asfreq("MS")
    print(f"Months of data: {len(s)} ({s.index[0]:%Y-%m} to {s.index[-1]:%Y-%m})")

    # ---- Backtest: hide the last 3 months, predict them, compare ----
    train, test = s.iloc[:-TEST_MONTHS], s.iloc[-TEST_MONTHS:]
    rows, preds = [], {}
    for name, fn in MODELS.items():
        p = fn(train, TEST_MONTHS)
        preds[name] = p
        rows.append({"model": name, "MAPE_%": round(mape(test, p), 1),
                     "RMSE": round(rmse(test, p), 0)})
    results = pd.DataFrame(rows).sort_values("MAPE_%").reset_index(drop=True)
    print("\n--- Backtest on the last 3 months ---")
    print(results.to_string(index=False))

    best = results.loc[0, "model"]
    best_rmse = rmse(test, preds[best])
    print(f"\nBest model: {best}")

    # ---- Refit on all data and forecast the next 3 months ----
    future_idx = pd.date_range(s.index[-1] + pd.offsets.MonthBegin(1),
                               periods=HORIZON, freq="MS")
    future = MODELS[best](s, HORIZON)
    fc = pd.DataFrame({
        "month_label": future_idx.strftime("%Y-%m"),
        "kind": "forecast",
        "revenue": np.round(future, 2),
        "lower": np.round(future - best_rmse, 2),
        "upper": np.round(future + best_rmse, 2),
    })
    hist = pd.DataFrame({
        "month_label": s.index.strftime("%Y-%m"),
        "kind": "actual",
        "revenue": np.round(s.values, 2),
        "lower": np.nan,
        "upper": np.nan,
    })
    final = pd.concat([hist, fc], ignore_index=True)
    final.to_csv("data/processed/forecast.csv", index=False)

    print("\n--- Forecast (next 3 months) ---")
    print(fc[["month_label", "revenue", "lower", "upper"]].to_string(index=False))

    # ---- Chart ----
    plt.figure(figsize=(10, 4.5))
    plt.plot(s.index, s.values, marker="o", label="Actual")
    plt.plot(test.index, preds[best], "--", marker="x", color="gray",
             label="Backtest prediction")
    plt.plot(future_idx, future, marker="o", color="#e07b39", label="Forecast")
    plt.fill_between(future_idx, future - best_rmse, future + best_rmse,
                     color="#e07b39", alpha=0.2, label="Approx. range (±RMSE)")
    plt.title(f"Monthly Revenue Forecast ({best})")
    plt.ylabel("Revenue")
    plt.legend()
    plt.tight_layout()
    plt.savefig(OUT / "05_forecast.png", dpi=150)
    plt.close()
    print("\nChart saved to", (OUT / "05_forecast.png").resolve())

    write_table(final, "FORECAST_REVENUE")


if __name__ == "__main__":
    main()