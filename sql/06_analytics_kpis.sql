--transaction view
CREATE OR REPLACE VIEW analytics.vw_transaction_lines_clean AS

WITH ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY
                invoice,
                stock_code,
                description,
                quantity,
                invoice_date,
                price,
                customer_id,
                country
            ORDER BY raw_id
        ) AS row_num

    FROM staging.retail_transactions
)

SELECT
    raw_id,
    invoice,
    stock_code,
    description,
    quantity,
    invoice_date,
    price,
    customer_id,
    country,
    cancellation_flag,

    CASE
        WHEN cancellation_flag = FALSE
         AND quantity > 0
         AND price > 0
        THEN quantity * price
        ELSE 0
    END AS gross_sales,

    CASE
        WHEN cancellation_flag = TRUE
         AND quantity < 0
         AND price > 0
        THEN ABS(quantity * price)
        ELSE 0
    END AS cancellation_value,

    CASE
        WHEN cancellation_flag = FALSE
         AND quantity < 0
         AND price > 0
        THEN ABS(quantity * price)
        ELSE 0
    END AS return_credit_value,

    CASE
        WHEN cancellation_flag = FALSE
         AND quantity > 0
        THEN quantity
        ELSE 0
    END AS units_sold

FROM ranked
WHERE row_num = 1;


--daily sales view

CREATE OR REPLACE VIEW analytics.vw_daily_sales AS

SELECT
    invoice_date::DATE AS sales_date,

    SUM(gross_sales) AS gross_sales,

    SUM(cancellation_value) AS cancellation_value,

    SUM(return_credit_value) AS return_credit_value,

    SUM(gross_sales)
      - SUM(cancellation_value)
      - SUM(return_credit_value) AS net_revenue_proxy,

    COUNT(DISTINCT invoice) FILTER (
        WHERE cancellation_flag = FALSE
          AND invoice IS NOT NULL
    ) AS total_orders,

    COUNT(DISTINCT customer_id) AS unique_customers,

    SUM(units_sold) AS units_sold

FROM analytics.vw_transaction_lines_clean

WHERE invoice_date IS NOT NULL

GROUP BY invoice_date::DATE;


--monthly sales view

CREATE OR REPLACE VIEW analytics.vw_monthly_sales AS

SELECT
    DATE_TRUNC('month', sales_date)::DATE AS sales_month,

    SUM(gross_sales) AS gross_sales,

    SUM(cancellation_value) AS cancellation_value,

    SUM(return_credit_value) AS return_credit_value,

    SUM(net_revenue_proxy) AS net_revenue_proxy,

    SUM(total_orders) AS total_orders,

    SUM(units_sold) AS units_sold

FROM analytics.vw_daily_sales

GROUP BY DATE_TRUNC('month', sales_date)::DATE;


--overall kpi's
SELECT
    ROUND(SUM(gross_sales), 2) AS gross_sales,
    ROUND(SUM(cancellation_value), 2) AS cancellation_value,
    ROUND(SUM(return_credit_value), 2) AS return_credit_value,

    ROUND(
        SUM(net_revenue_proxy), 2
    ) AS net_revenue_proxy,

    SUM(total_orders) AS total_orders,
    SUM(units_sold) AS units_sold

FROM analytics.vw_daily_sales;

--Product performance
SELECT
    stock_code,
    MAX(description) AS product_name,
    ROUND(SUM(gross_sales), 2) AS gross_sales,
    SUM(units_sold) AS units_sold

FROM analytics.vw_transaction_lines_clean

GROUP BY stock_code

ORDER BY gross_sales DESC

LIMIT 20;

--Country performance
SELECT
    country,
    ROUND(SUM(gross_sales), 2) AS gross_sales,
    ROUND(SUM(cancellation_value), 2) AS cancellation_value,
    COUNT(DISTINCT invoice) FILTER (
        WHERE cancellation_flag = FALSE
    ) AS total_orders

FROM analytics.vw_transaction_lines_clean

GROUP BY country

ORDER BY gross_sales DESC;
