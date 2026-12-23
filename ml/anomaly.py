from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from db import query, write_table

OUT = Path("docs/screenshots")
OUT.mkdir(parents=True, exist_ok=True)

SQL = """
SELECT d.FULL_DATE AS DAY, SUM(i.PRICE) AS REVENUE
FROM FACT_ORDERS o
JOIN FACT_ORDER_ITEMS i ON o.ORDER_ID = i.ORDER_ID
JOIN DIM_DATE d ON o.ORDER_DATE_KEY = d.DATE_KEY
WHERE o.ORDER_STATUS = 'delivered'
  AND d.YEAR_MONTH BETWEEN '2017-01' AND '2018-08'
GROUP BY d.FULL_DATE
ORDER BY d.FULL_DATE
"""

WINDOW = 8          # weeks used as the "normal" baseline
DROP_Z = -2.0       # flag drops at or below this z-score
SPIKE_Z = 2.5       # flag spikes at or above this z-score


def main():
    daily = query(SQL)
    daily["day"] = pd.to_datetime(daily["day"])
    s = daily.set_index("day")["revenue"].astype(float)

    # Weekly totals (weeks end on Sunday); drop the first and last partial weeks
    weekly = s.resample("W-SUN").sum().iloc[1:-1]

    prev = weekly.shift(1)
    base_mean = prev.rolling(WINDOW, min_periods=6).mean()
    base_std = prev.rolling(WINDOW, min_periods=6).std()
    z = (weekly - base_mean) / base_std

    out = pd.DataFrame({
        "week_end": weekly.index.strftime("%Y-%m-%d"),
        "revenue": weekly.round(2).values,
        "baseline": base_mean.round(2).values,
        "z_score": z.round(2).values,
    })
    out["flag"] = np.select(
        [out["z_score"] <= DROP_Z, out["z_score"] >= SPIKE_Z],
        ["drop", "spike"], default="normal",
    )
    out["pct_vs_baseline"] = ((out["revenue"] / out["baseline"] - 1) * 100).round(1)

    flagged = out[out["flag"] != "normal"]
    print(f"Weeks analysed: {len(out)}")
    print(f"Drops flagged:  {(out['flag'] == 'drop').sum()}")
    print(f"Spikes flagged: {(out['flag'] == 'spike').sum()}")
    print("\n--- Flagged weeks ---")
    print(flagged[["week_end", "revenue", "baseline", "pct_vs_baseline",
                   "z_score", "flag"]].to_string(index=False))

    # ---- Chart ----
    x = pd.to_datetime(out["week_end"])
    plt.figure(figsize=(11, 4.5))
    plt.plot(x, out["revenue"], label="Weekly revenue")
    plt.plot(x, out["baseline"], "--", color="gray", label="8-week baseline")
    d = out["flag"] == "drop"
    sp = out["flag"] == "spike"
    plt.scatter(x[d], out.loc[d, "revenue"], color="red", s=60, zorder=3, label="Unusual drop")
    plt.scatter(x[sp], out.loc[sp, "revenue"], color="green", s=60, zorder=3, label="Unusual spike")
    plt.title("Weekly Revenue with Anomaly Detection")
    plt.ylabel("Revenue")
    plt.legend()
    plt.tight_layout()
    plt.savefig(OUT / "06_anomalies.png", dpi=150)
    plt.close()
    print("\nChart saved to", (OUT / "06_anomalies.png").resolve())

    write_table(out, "REVENUE_ANOMALIES")


if __name__ == "__main__":
    main()