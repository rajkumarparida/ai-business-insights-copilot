import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st

from app.sql_guard import UnsafeSQL, validate_sql
from app.text_to_sql import generate_sql, summarize
from db import query

st.set_page_config(page_title="AI Business Insights Copilot", page_icon="📊", layout="wide")
st.title("📊 AI Business Insights Copilot")
st.caption("Ask a business question in plain English. The app writes a safe, read-only "
           "SQL query, runs it on Snowflake, and explains the result.")

EXAMPLES = [
    "What was monthly revenue and month-over-month growth in 2018?",
    "Top 10 product categories by revenue",
    "Which states have the highest late delivery rate?",
    "How do review scores differ between late and on-time orders?",
    "What percentage of customers ordered more than once?",
    "Show the weeks flagged as unusual drops or spikes",
]

with st.sidebar:
    st.header("Try these")
    for ex in EXAMPLES:
        if st.button(ex, use_container_width=True):
            st.session_state["q"] = ex
    st.markdown("---")
    st.caption("Safety: one SELECT only, allow-listed tables, 1,000-row cap, "
               "read-only Snowflake role.")

question = st.text_input("Your question", key="q")


def auto_chart(df: pd.DataFrame):
    if df.shape[1] < 2 or df.empty:
        return
    x = df.columns[0]
    ys = [c for c in df.columns[1:] if pd.api.types.is_numeric_dtype(df[c])]
    if not ys:
        return
    data = df.set_index(x)[ys]
    time_like = any(k in x.lower() for k in ("month", "date", "week", "day", "year"))
    (st.line_chart if time_like else st.bar_chart)(data)


if st.button("Ask", type="primary") and question.strip():
    try:
        with st.spinner("Writing SQL..."):
            raw_sql = generate_sql(question)
        safe_sql = validate_sql(raw_sql)
        with st.spinner("Running on Snowflake..."):
            df = query(safe_sql, role=os.environ.get("SNOWFLAKE_READONLY_ROLE"))
        for c in df.columns:
            if df[c].dtype == object:
                conv = pd.to_numeric(df[c], errors="coerce")
                if conv.notna().all():
                    df[c] = conv

        if df.empty:
            st.warning("The query ran but returned no rows.")
        else:
            with st.spinner("Summarising..."):
                insight = summarize(question, raw_sql, df)
            st.subheader("Insight")
            st.write(insight)
            auto_chart(df)
            st.subheader("Data")
            st.dataframe(df, use_container_width=True)
        with st.expander("Show the SQL that was run"):
            st.code(raw_sql, language="sql")
    except UnsafeSQL as e:
        st.error(f"Blocked by the safety check: {e}")
    except ValueError as e:
        st.warning(str(e))
    except Exception as e:
        st.error(f"Something went wrong: {e}")