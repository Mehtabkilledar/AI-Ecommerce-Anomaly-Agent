
DROP TABLE IF EXISTS staging.retail_transactions;

CREATE TABLE staging.retail_transactions AS

WITH typed_data AS (
    SELECT
        raw_id,

        NULLIF(TRIM(invoice), '') AS invoice,
        NULLIF(TRIM(stock_code), '') AS stock_code,
        NULLIF(TRIM(description), '') AS description,

        CASE
            WHEN TRIM(quantity) ~ '^[+-]?[0-9]+(\.[0-9]+)?$'
            THEN TRIM(quantity)::NUMERIC
            ELSE NULL
        END AS quantity,

        CASE
            WHEN TRIM(invoice_date) ~
            '^[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}:[0-9]{2}'
            THEN TRIM(invoice_date)::TIMESTAMP
            ELSE NULL
        END AS invoice_date,

        CASE
            WHEN TRIM(price) ~ '^[+-]?[0-9]+(\.[0-9]+)?$'
            THEN TRIM(price)::NUMERIC
            ELSE NULL
        END AS price,

        CASE
            WHEN TRIM(customer_id) ~ '^[0-9]+(\.0+)?$'
            THEN TRIM(customer_id)::NUMERIC
            ELSE NULL
        END AS customer_id,

        NULLIF(TRIM(country), '') AS country,

        source_sheet,
        source_row,

        invoice AS raw_invoice,
        quantity AS raw_quantity,
        invoice_date AS raw_invoice_date,
        price AS raw_price,
        customer_id AS raw_customer_id

    FROM raw.retail_transactions
),

duplicate_check AS (
    SELECT
        *,
        COUNT(*) OVER (
            PARTITION BY
                invoice,
                stock_code,
                description,
                quantity,
                invoice_date,
                price,
                customer_id,
                country
        ) AS duplicate_count

    FROM typed_data
)

SELECT
    *,

    customer_id IS NULL AS missing_customer_flag,

    invoice_date IS NULL AS invalid_date_flag,

    quantity IS NULL AS invalid_quantity_flag,

    price IS NULL AS invalid_price_flag,

    quantity < 0 AS negative_quantity_flag,

    price = 0 AS zero_price_flag,

    price < 0 AS negative_price_flag,

    UPPER(invoice) LIKE 'C%' AS cancellation_flag,

    duplicate_count > 1 AS duplicate_flag

FROM duplicate_check;
