--Total records
SELECT COUNT(*) AS total_records
FROM raw.retail_transactions;

--Records by worksheet
SELECT
    source_sheet,
    COUNT(*) AS total_records
FROM raw.retail_transactions
GROUP BY source_sheet
ORDER BY source_sheet;

--Unique invoices
SELECT COUNT(DISTINCT invoice) AS unique_invoices
FROM raw.retail_transactions;

--Unique customers
SELECT COUNT(DISTINCT customer_id) AS unique_customers
FROM raw.retail_transactions
WHERE customer_id IS NOT NULL
  AND TRIM(customer_id) <> '';

--Missing customer IDs
SELECT COUNT(*) AS missing_customer_ids
FROM raw.retail_transactions
WHERE customer_id IS NULL
   OR TRIM(customer_id) = '';

 --Date range
 SELECT
    MIN(invoice_date) AS earliest_date,
    MAX(invoice_date) AS latest_date
FROM raw.retail_transactions;

--Inspect original records
SELECT *
FROM raw.retail_transactions
ORDER BY raw_id
LIMIT 10;