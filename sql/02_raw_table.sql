
CREATE TABLE IF NOT EXISTS raw.retail_transactions (
    raw_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice TEXT,
    stock_code TEXT,
    description TEXT,
    quantity TEXT,
    invoice_date TEXT,
    price TEXT,
    customer_id TEXT,
    country TEXT,
    source_sheet TEXT NOT NULL,
    source_row BIGINT NOT NULL,
    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);
