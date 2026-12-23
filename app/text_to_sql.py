import os
import time

import pandas as pd
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"].strip())
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

SCHEMA_PROMPT = """You are a Snowflake SQL expert for an e-commerce analytics warehouse
(Olist, Brazil). Orders run from 2017-01 to 2018-08. Write ONE read-only Snowflake SQL
query that answers the user's question. Reply with only the SQL inside a ```sql block.
If the question cannot be answered from these tables, or asks to change data,
reply with exactly: CANNOT_ANSWER

Tables (use unqualified names):
FACT_ORDERS(ORDER_ID, CUSTOMER_ID, ORDER_DATE_KEY, ORDER_STATUS, ORDER_PURCHASE_TIMESTAMP,
  ORDER_DELIVERED_CUSTOMER_DATE, ORDER_ESTIMATED_DELIVERY_DATE, DELIVERY_DAYS,
  IS_LATE, REVIEW_SCORE, PAYMENT_VALUE, PAYMENT_TYPE)   -- one row per order
FACT_ORDER_ITEMS(ORDER_ID, ORDER_ITEM_ID, PRODUCT_ID, SELLER_ID, PRICE, FREIGHT_VALUE)
DIM_CUSTOMER(CUSTOMER_ID, CUSTOMER_UNIQUE_ID, CUSTOMER_ZIP_CODE_PREFIX, CUSTOMER_CITY, CUSTOMER_STATE)
DIM_PRODUCT(PRODUCT_ID, CATEGORY)   -- category names are English, snake_case
DIM_SELLER(SELLER_ID, SELLER_ZIP_CODE_PREFIX, SELLER_CITY, SELLER_STATE)
DIM_DATE(DATE_KEY, FULL_DATE, YEAR, QUARTER, MONTH, MONTH_NAME, YEAR_MONTH, DAY_OF_WEEK, IS_WEEKEND)
FORECAST_REVENUE(MONTH_LABEL, KIND, REVENUE, LOWER, UPPER)  -- KIND is 'actual' or 'forecast'
REVENUE_ANOMALIES(WEEK_END, REVENUE, BASELINE, Z_SCORE, FLAG, PCT_VS_BASELINE)  -- FLAG: drop/spike/normal

Joins: FACT_ORDERS.ORDER_DATE_KEY = DIM_DATE.DATE_KEY; FACT_ORDERS.CUSTOMER_ID = DIM_CUSTOMER.CUSTOMER_ID;
FACT_ORDER_ITEMS.ORDER_ID = FACT_ORDERS.ORDER_ID; FACT_ORDER_ITEMS.PRODUCT_ID = DIM_PRODUCT.PRODUCT_ID;
FACT_ORDER_ITEMS.SELLER_ID = DIM_SELLER.SELLER_ID.

Business rules:
- Revenue = SUM(FACT_ORDER_ITEMS.PRICE) for orders with ORDER_STATUS = 'delivered'.
- Only 2017-01 to 2018-08 has full data; keep DIM_DATE.YEAR_MONTH within that range unless asked otherwise.
- IS_LATE is 1 (late), 0 (on time) or NULL (not delivered).
- Unique people are identified by DIM_CUSTOMER.CUSTOMER_UNIQUE_ID, not CUSTOMER_ID.
- Use Snowflake syntax (QUALIFY, IFF, DATE_TRUNC). Always alias columns clearly and sort results sensibly.
"""


def _chat(system: str, user: str, max_tokens: int) -> str:
    last_error = None
    for attempt in range(3):
        try:
            resp = client.models.generate_content(
                model=MODEL,
                contents=user,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    temperature=0,
                    max_output_tokens=max_tokens,
                ),
            )
            return (resp.text or "").strip()
        except Exception as e:  # rate limit or temporary error on the free tier
            last_error = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"The AI service did not respond: {last_error!r}")


def generate_sql(question: str) -> str:
    text = _chat(SCHEMA_PROMPT, question, 4000)
    if "CANNOT_ANSWER" in text:
        raise ValueError("That question can't be answered from this data.")
    if "```" in text:
        text = text.split("```sql")[-1] if "```sql" in text else text.split("```")[1]
        text = text.split("```")[0]
    return text.strip()


def summarize(question: str, sql: str, df: pd.DataFrame) -> str:
    sample = df.head(25).to_csv(index=False)
    system = ("You are a business analyst. Using ONLY the numbers in the data given, "
              "answer the question in 2-3 plain sentences. Do not invent causes or "
              "numbers that are not in the data.")
    user = f"Question: {question}\n\nData (first rows, CSV):\n{sample}"
    return _chat(system, user, 1500)