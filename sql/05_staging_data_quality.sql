--Complete data-quality report
SELECT
    COUNT(*) AS total_records,

    COUNT(*) FILTER (
        WHERE missing_customer_flag
    ) AS missing_customer_ids,

    COUNT(*) FILTER (
        WHERE invalid_date_flag
    ) AS invalid_dates,

    COUNT(*) FILTER (
        WHERE invalid_quantity_flag
    ) AS invalid_quantities,

    COUNT(*) FILTER (
        WHERE invalid_price_flag
    ) AS invalid_prices,

    COUNT(*) FILTER (
        WHERE negative_quantity_flag
    ) AS negative_quantity_rows,

    COUNT(*) FILTER (
        WHERE zero_price_flag
    ) AS zero_price_rows,

    COUNT(*) FILTER (
        WHERE negative_price_flag
    ) AS negative_price_rows,

    COUNT(*) FILTER (
        WHERE cancellation_flag
    ) AS cancelled_invoice_rows,

    COUNT(*) FILTER (
        WHERE duplicate_flag
    ) AS rows_in_duplicate_groups

FROM staging.retail_transactions;


--Excess duplicate records
SELECT
    SUM(record_count - 1) AS excess_duplicate_rows
FROM (
    SELECT COUNT(*) AS record_count
    FROM staging.retail_transactions
    GROUP BY
        invoice,
        stock_code,
        description,
        quantity,
        invoice_date,
        price,
        customer_id,
        country
    HAVING COUNT(*) > 1
) duplicates;

--Compare raw and staging record counts
SELECT
    (SELECT COUNT(*)
     FROM raw.retail_transactions) AS raw_records,

    (SELECT COUNT(*)
     FROM staging.retail_transactions) AS staging_records;

--. Inspect negative quantities
SELECT *
FROM staging.retail_transactions
WHERE negative_quantity_flag
LIMIT 20;

--Inspect missing customer IDs
SELECT *
FROM staging.retail_transactions
WHERE missing_customer_flag
LIMIT 20;