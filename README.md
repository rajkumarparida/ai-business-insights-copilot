# AI Business Insights Copilot

An end-to-end analytics project on the Olist Brazilian e-commerce dataset (about 100K orders, 2017-2018): a Snowflake star-schema warehouse, KPI SQL, a Power BI dashboard, revenue forecasting and anomaly detection, and a natural-language "ask your data" app with a SQL safety layer.

**Stack:** Python (Pandas, statsmodels, scikit-learn) | Snowflake | SQL | Power BI | Streamlit | Gemini API | sqlglot

---

## Business question

Where is revenue coming from, how reliable is delivery, and how does delivery performance affect customer satisfaction? Can business users get answers without waiting for an analyst?

## Key findings

All figures are for delivered orders between 2017-01 and 2018-08 and were reconciled between Pandas and the Snowflake warehouse.

- **Scale:** 96,211 delivered orders, about 13.18M BRL in revenue, average order value 137.
- **Delivery hurts satisfaction:** 8.0% of deliveries were late. Late orders averaged a review score of **2.57** against **4.29** for on-time orders, a gap of about 1.7 stars. Average delivery time was 12.1 days.
- **Forecast:** four models were compared on a 3-month holdout. The best was a simple 3-month average (**MAPE 13.4%**), followed closely by ARIMA(1,1,1) at 13.5%. Holt damped trend was worst at 29.8%. The next-3-month forecast is about 854K per month.
- **Anomalies:** a rolling z-score detector on weekly revenue (85 weeks) flagged 6 spikes and 1 drop. The biggest was the week ending 2017-11-26 at **+166%** vs baseline (z = 20.1), which matches Black Friday. The only drop was the week ending 2018-05-27 at **-44%**.
- **Retention:** [ADD YOUR REPEAT-CUSTOMER RATE FROM SQL KPI QUERY 4 HERE, OR DELETE THIS LINE]

## Architecture

```mermaid
flowchart LR
    A[Olist CSVs] --> B[Python / Pandas ETL]
    B --> C[(Snowflake star schema)]
    C --> D[SQL KPIs and quality checks]
    C --> E[Power BI dashboard]
    C --> F[Forecast and anomaly detection]
    F --> C
    C --> G[Streamlit text-to-SQL app]
    H[Gemini LLM] --> G
    I[SQL safety guard] --> G
```

## Data model

Star schema in Snowflake (`OLIST_DB.ANALYTICS`):

| Table | Grain |
|---|---|
| `FACT_ORDERS` | one row per order (status, delivery days, late flag, review score, payment) |
| `FACT_ORDER_ITEMS` | one row per item sold (price, freight, product, seller) |
| `DIM_CUSTOMER`, `DIM_PRODUCT`, `DIM_SELLER`, `DIM_DATE` | dimensions |
| `FORECAST_REVENUE`, `REVENUE_ANOMALIES` | outputs written back by the ML scripts |

Row counts after load: 99,441 orders, 112,650 order items, 99,441 customers, 32,951 products, 3,095 sellers, 1,096 dates.

## What each part does

**1. ETL and cleaning (`etl/`)**
Parses dates, builds delivery-time and late-delivery columns, keeps one review per order, translates product categories to English, and loads the cleaned tables into Snowflake.

**2. SQL (`sql/`)**
- `01_create_schema.sql` creates the star schema.
- `02_data_quality_checks.sql` checks row counts, duplicate keys, orphan records, nulls and revenue reconciliation.
- `03_kpi_queries.sql` has KPI queries using CTEs and window functions: month-over-month growth, rolling averages, category share, regional sales, repeat customers, late-delivery impact and top sellers per state.

**3. Power BI dashboard**
Revenue, orders, average order value, late-delivery rate and average review, with revenue by month, category and state, and review score by delivery status. Filters for year and state.

**4. Forecasting and anomaly detection (`ml/`)**
`forecast.py` runs a backtest across four models and forecasts three months. `anomaly.py` compares each week to the previous eight weeks and flags unusual drops and spikes.

**5. "Ask your data" app (`app/`)**
A user types a business question in plain English. The app asks the Gemini model for a Snowflake query, validates it, runs it, then shows a chart, the data, a short written insight, and the SQL that was used.

## Safety design of the app

A language model can write wrong or harmful SQL, so the app never runs its output directly:

- Exactly one `SELECT` statement is allowed; inserts, updates, drops and multi-statement queries are rejected.
- Only an allow-list of tables can be queried.
- Results are capped at 1,000 rows.
- The app connects with a read-only Snowflake role (`COPILOT_READER`).
- The generated SQL is always shown to the user.
- The guard has unit tests in `tests/test_sql_guard.py`.

## Screenshots

| | |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![App](docs/screenshots/app.png) |
| ![Forecast](docs/screenshots/05_forecast.png) | ![Anomalies](docs/screenshots/06_anomalies.png) |

## Project structure

```
ai-business-insights-copilot/
├── app/
│   ├── streamlit_app.py     # chat interface
│   ├── text_to_sql.py       # prompt and LLM calls
│   └── sql_guard.py         # SQL safety checks
├── etl/
│   ├── clean.py             # cleaning
│   ├── eda.py               # exploratory charts
│   └── load_snowflake.py    # warehouse loader
├── ml/
│   ├── forecast.py
│   └── anomaly.py
├── sql/
│   ├── 01_create_schema.sql
│   ├── 02_data_quality_checks.sql
│   └── 03_kpi_queries.sql
├── tests/
│   └── test_sql_guard.py
├── docs/screenshots/
├── db.py                    # Snowflake helper
├── requirements.txt
└── .env.example
```

## How to run it

1. Download the [Olist Brazilian E-Commerce dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) from Kaggle and place the CSV files in `data/raw/`.
2. Create a virtual environment and install packages:
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Create a Snowflake warehouse, database `OLIST_DB` with schema `ANALYTICS`, and a read-only role for the app.
4. Copy `.env.example` to `.env` and fill in your Snowflake and Gemini values. Never commit `.env`.
5. Run the pipeline:
   ```
   python etl/clean.py
   python etl/load_snowflake.py
   python -m ml.forecast
   python -m ml.anomaly
   ```
6. Run the SQL files in `sql/` in a Snowflake worksheet to reproduce the checks and KPIs.
7. Start the app:
   ```
   streamlit run app/streamlit_app.py
   ```

## Limitations

- Only 20 months of data, so forecasts are rough. The best model was a simple average, and none of the models capture seasonal peaks such as Black Friday.
- The anomaly baseline lags behind fast growth, so some flagged weeks reflect business growth more than true anomalies.
- The language model can still write incorrect SQL that passes the safety checks. That is why the SQL is shown, and answers should be checked against the KPI queries.
- The dataset is historical and from a single marketplace, so findings should not be generalised.

## Possible next steps

- Model the transformations in dbt with automated tests.
- Schedule the pipeline with an orchestrator.
- Add seasonality-aware forecasting once more history is available.
- Add evaluation of the text-to-SQL answers against a set of known questions.

## Data and credits

Dataset: Olist Brazilian E-Commerce Public Dataset on Kaggle (see the dataset page for its license and terms). Prices are in Brazilian reais.

## Author

**Raj Kumar Parida** | [LinkedIn](https://linkedin.com/in/rajkumarparida) | [GitHub](https://github.com/rajkumarparida) | hello.rajparida@gmail.com