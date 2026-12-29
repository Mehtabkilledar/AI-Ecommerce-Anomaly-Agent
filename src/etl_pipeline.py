
import os
import pandas as pd
import psycopg

from dotenv import load_dotenv
from pathlib import Path

# --------------------------------------------------
# 1. PROJECT CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env")

DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": os.getenv("DB_PORT"),
    "dbname": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD")
}

OUTPUT_FILE = PROJECT_ROOT / "data" / "processed" / "daily_kpis.csv"


# --------------------------------------------------
# 2. EXTRACT DATA FROM POSTGRESQL
# --------------------------------------------------

def extract_daily_kpis():

    query = """
        SELECT
            sales_date,
            gross_sales,
            cancellation_value,
            return_credit_value,
            net_revenue_proxy,
            total_orders,
            unique_customers,
            units_sold
        FROM analytics.vw_daily_sales
        ORDER BY sales_date;
    """

    print("Connecting to PostgreSQL...")

    with psycopg.connect(**DB_CONFIG) as conn:

        with conn.cursor() as cur:

            cur.execute(query)

            records = cur.fetchall()

            columns = [
                column.name
                for column in cur.description
            ]

    df = pd.DataFrame(records, columns=columns)

    print(f"Extracted records: {len(df):,}")

    return df




# --------------------------------------------------
# 3. TRANSFORM DATA
# --------------------------------------------------

def transform_data(df):

    print("Transforming data...")

    df["sales_date"] = pd.to_datetime(
        df["sales_date"],
        errors="coerce"
    )

    numeric_columns = [
        "gross_sales",
        "cancellation_value",
        "return_credit_value",
        "net_revenue_proxy",
        "total_orders",
        "unique_customers",
        "units_sold"
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    df = df.sort_values("sales_date").reset_index(drop=True)

    return df



# --------------------------------------------------
# 4. VALIDATE DATA
# --------------------------------------------------

def validate_data(df):

    print("Validating extracted data...")

    if df.empty:
        raise ValueError("No records extracted from PostgreSQL.")

    if df["sales_date"].isna().any():
        raise ValueError("Missing or invalid sales dates found.")

    if df["sales_date"].duplicated().any():
        raise ValueError("Duplicate daily dates found.")

    required_columns = [
        "gross_sales",
        "cancellation_value",
        "return_credit_value",
        "net_revenue_proxy",
        "total_orders",
        "unique_customers",
        "units_sold"
    ]

    if df[required_columns].isna().any().any():
        raise ValueError("Missing KPI values found.")

    if (df["total_orders"] < 0).any():
        raise ValueError("Negative order counts found.")

    print("Data validation passed.")



# --------------------------------------------------
# 5. LOAD PROCESSED DATA
# --------------------------------------------------

def load_data(df):

    print("Saving processed KPI dataset...")

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    df.to_csv(
        OUTPUT_FILE,
        index=False
    )

    print(f"Output saved: {OUTPUT_FILE}")



# --------------------------------------------------
# 6. RUN COMPLETE ETL PIPELINE
# --------------------------------------------------

def main():

    print("\n================================")
    print("ECOMMERCE ETL PIPELINE STARTED")
    print("================================\n")

    df = extract_daily_kpis()

    df = transform_data(df)

    validate_data(df)

    load_data(df)

    print("\n================================")
    print("ETL PIPELINE COMPLETED SUCCESSFULLY")
    print("================================")


if __name__ == "__main__":
    main()
