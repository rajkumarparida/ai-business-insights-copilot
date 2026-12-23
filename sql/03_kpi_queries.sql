USE ROLE ACCOUNTADMIN;
USE WAREHOUSE COPILOT_WH;
USE DATABASE OLIST_DB;
USE SCHEMA ANALYTICS;

-- Monthly revenue and month-over-month growth (CTE + LAG)

WITH monthly AS (
    SELECT d.YEAR_MONTH,
           SUM(i.PRICE) AS revenue,
           COUNT(DISTINCT o.ORDER_ID) AS orders
    FROM FACT_ORDERS o
    JOIN FACT_ORDER_ITEMS i ON o.ORDER_ID = i.ORDER_ID
    JOIN DIM_DATE d ON o.ORDER_DATE_KEY = d.DATE_KEY
    WHERE o.ORDER_STATUS = 'delivered'
      AND d.YEAR_MONTH BETWEEN '2017-01' AND '2018-08'
    GROUP BY d.YEAR_MONTH
)
SELECT YEAR_MONTH,
       ROUND(revenue, 2) AS revenue,
       orders,
       ROUND((revenue - LAG(revenue) OVER (ORDER BY YEAR_MONTH))
             / NULLIF(LAG(revenue) OVER (ORDER BY YEAR_MONTH), 0) * 100, 1) AS mom_growth_pct,
       ROUND(AVG(revenue) OVER (ORDER BY YEAR_MONTH
             ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS rolling_3m_avg
FROM monthly
ORDER BY YEAR_MONTH;

-- Top 10 categories with revenue share (RANK + window SUM)

WITH cat AS (
    SELECT p.CATEGORY, SUM(i.PRICE) AS revenue
    FROM FACT_ORDER_ITEMS i
    JOIN FACT_ORDERS o ON i.ORDER_ID = o.ORDER_ID
    JOIN DIM_PRODUCT p ON i.PRODUCT_ID = p.PRODUCT_ID
    WHERE o.ORDER_STATUS = 'delivered'
    GROUP BY p.CATEGORY
)
SELECT RANK() OVER (ORDER BY revenue DESC) AS rnk,
       CATEGORY,
       ROUND(revenue, 2) AS revenue,
       ROUND(revenue / SUM(revenue) OVER () * 100, 1) AS revenue_share_pct
FROM cat
QUALIFY rnk <= 10
ORDER BY rnk;

-- Regional sales by state

SELECT c.CUSTOMER_STATE,
       ROUND(SUM(i.PRICE), 2) AS revenue,
       COUNT(DISTINCT o.ORDER_ID) AS orders,
       ROUND(SUM(i.PRICE) / COUNT(DISTINCT o.ORDER_ID), 2) AS avg_order_value,
       RANK() OVER (ORDER BY SUM(i.PRICE) DESC) AS revenue_rank
FROM FACT_ORDERS o
JOIN FACT_ORDER_ITEMS i ON o.ORDER_ID = i.ORDER_ID
JOIN DIM_CUSTOMER c ON o.CUSTOMER_ID = c.CUSTOMER_ID
WHERE o.ORDER_STATUS = 'delivered'
GROUP BY c.CUSTOMER_STATE
ORDER BY revenue_rank
LIMIT 10;

-- Customer retention (repeat customers)

WITH cust_orders AS (
    SELECT c.CUSTOMER_UNIQUE_ID,
           COUNT(DISTINCT o.ORDER_ID) AS order_count
    FROM FACT_ORDERS o
    JOIN DIM_CUSTOMER c ON o.CUSTOMER_ID = c.CUSTOMER_ID
    WHERE o.ORDER_STATUS = 'delivered'
    GROUP BY c.CUSTOMER_UNIQUE_ID
)
SELECT COUNT(*) AS total_customers,
       SUM(IFF(order_count > 1, 1, 0)) AS repeat_customers,
       ROUND(SUM(IFF(order_count > 1, 1, 0)) / COUNT(*) * 100, 2) AS repeat_rate_pct
FROM cust_orders;

-- Late delivery impact on reviews

SELECT IFF(IS_LATE = 1, 'Late', 'On time') AS delivery_status,
       COUNT(*) AS orders,
       ROUND(AVG(REVIEW_SCORE), 2) AS avg_review,
       ROUND(AVG(DELIVERY_DAYS), 1) AS avg_delivery_days
FROM FACT_ORDERS
WHERE ORDER_STATUS = 'delivered' AND IS_LATE IS NOT NULL AND REVIEW_SCORE IS NOT NULL
GROUP BY 1;

-- Top sellers within each state (ROW_NUMBER)

WITH seller_rev AS (
    SELECT s.SELLER_ID, s.SELLER_STATE, SUM(i.PRICE) AS revenue
    FROM FACT_ORDER_ITEMS i
    JOIN FACT_ORDERS o ON i.ORDER_ID = o.ORDER_ID
    JOIN DIM_SELLER s ON i.SELLER_ID = s.SELLER_ID
    WHERE o.ORDER_STATUS = 'delivered'
    GROUP BY s.SELLER_ID, s.SELLER_STATE
)
SELECT SELLER_STATE, SELLER_ID, ROUND(revenue, 2) AS revenue,
       ROW_NUMBER() OVER (PARTITION BY SELLER_STATE ORDER BY revenue DESC) AS rank_in_state
FROM seller_rev
QUALIFY rank_in_state <= 3
ORDER BY SELLER_STATE, rank_in_state;