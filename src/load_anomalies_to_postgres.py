
import os
from pathlib import Path

import pandas as pd
import psycopg
from dotenv import load_dotenv


# --------------------------------------------------
# 1. CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

CSV_PATH = BASE_DIR / "data" / "processed" / "anomaly_results.csv"

load_dotenv(BASE_DIR / ".env")


# --------------------------------------------------
# 2. REQUIRED CSV COLUMNS
# --------------------------------------------------

REQUIRED_COLUMNS = [
    "anomaly_date",
    "metric",
    "observed_value",
    "expected_value",
    "standard_z_score",
    "robust_z_score",
    "anomaly_score",
    "direction",
    "severity",
    "detection_method"
]


# --------------------------------------------------
# 3. LOAD AND VALIDATE CSV
# --------------------------------------------------

def load_anomaly_data():

    if not CSV_PATH.exists():
        raise FileNotFoundError(
            f"Anomaly CSV not found: {CSV_PATH}"
        )

    df = pd.read_csv(CSV_PATH)

    if df.empty:
        raise ValueError(
            "Anomaly CSV contains no records."
        )

    missing_columns = [
        col for col in REQUIRED_COLUMNS
        if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing columns: {missing_columns}"
        )

    df = df[REQUIRED_COLUMNS].copy()

    df["anomaly_date"] = pd.to_datetime(
        df["anomaly_date"],
        errors="coerce"
    ).dt.date

    if df["anomaly_date"].isna().any():
        raise ValueError("Invalid anomaly dates found.")

    if df["metric"].isna().any():
        raise ValueError("Missing metric names found.")

    if df["severity"].isna().any():
        raise ValueError("Missing severity values found.")

    if df.duplicated(
        subset=["anomaly_date", "metric"]
    ).any():
        raise ValueError(
            "Duplicate date and metric combinations found."
        )

    allowed_severities = {"Medium", "High", "Critical"}

    invalid_severities = (
        set(df["severity"].dropna().unique())
        - allowed_severities
    )

    if invalid_severities:
        raise ValueError(
            f"Invalid severity values: {invalid_severities}"
        )

    print("CSV validation successful.")
    print(f"Anomaly records loaded: {len(df)}")

    return df


# --------------------------------------------------
# 4. DATABASE CONNECTION
# --------------------------------------------------

def get_connection():

    required_env = [
        "DB_HOST",
        "DB_PORT",
        "DB_NAME",
        "DB_USER",
        "DB_PASSWORD"
    ]

    missing = [
        key for key in required_env
        if not os.getenv(key)
    ]

    if missing:
        raise ValueError(
            f"Missing environment variables: {missing}"
        )

    return psycopg.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )


# --------------------------------------------------
# 5. INSERT OR UPDATE ANOMALIES
# --------------------------------------------------

def insert_anomalies(df):

    insert_query = """
        INSERT INTO monitoring.anomaly_results (
            anomaly_date,
            metric,
            observed_value,
            expected_value,
            standard_z_score,
            robust_z_score,
            anomaly_score,
            direction,
            severity,
            detection_method
        )
        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s
        )
        ON CONFLICT (anomaly_date, metric)
        DO UPDATE SET
            observed_value = EXCLUDED.observed_value,
            expected_value = EXCLUDED.expected_value,
            standard_z_score = EXCLUDED.standard_z_score,
            robust_z_score = EXCLUDED.robust_z_score,
            anomaly_score = EXCLUDED.anomaly_score,
            direction = EXCLUDED.direction,
            severity = EXCLUDED.severity,
            detection_method = EXCLUDED.detection_method,
            detected_at = CURRENT_TIMESTAMP;
    """

    records = []

    for row in df.itertuples(index=False, name=None):

        cleaned_row = tuple(
    None if pd.isna(value)
    else value.item() if hasattr(value, "item")
    else value
    for value in row
)


        records.append(cleaned_row)

    with get_connection() as conn:

        with conn.cursor() as cur:

            cur.executemany(
                insert_query,
                records
            )

    print("Database loading completed.")
    print(f"Records processed: {len(records)}")


# --------------------------------------------------
# 6. MAIN EXECUTION
# --------------------------------------------------

def main():

    print("Starting anomaly database loading...")

    df = load_anomaly_data()

    insert_anomalies(df)

    print("Phase 7 execution completed.")


if __name__ == "__main__":
    main()
