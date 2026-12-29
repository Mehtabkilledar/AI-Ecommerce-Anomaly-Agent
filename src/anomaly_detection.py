
import numpy as np
import pandas as pd

from pathlib import Path


# ==================================================
# 1. PROJECT CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "daily_kpis.csv"
)

OUTPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "anomaly_results.csv"
)

WINDOW_SIZE = 14
MIN_PERIODS = 7

Z_THRESHOLD = 3.0
ROBUST_Z_THRESHOLD = 3.5


# ==================================================
# 2. LOAD DAILY KPI DATA
# ==================================================

def load_data():

    print("Loading daily KPI data...")

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Input file not found: {INPUT_FILE}. "
            "Run the ETL pipeline first."
        )

    df = pd.read_csv(INPUT_FILE)

    if df.empty:
        raise ValueError("Input KPI dataset is empty.")

    df["sales_date"] = pd.to_datetime(
        df["sales_date"],
        errors="coerce"
    )

    if df["sales_date"].isna().any():
        raise ValueError("Invalid sales dates found.")

    if df["sales_date"].duplicated().any():
        raise ValueError("Duplicate sales dates found.")

    df = df.sort_values("sales_date").reset_index(drop=True)

    return df


# ==================================================
# 3. PREPARE BUSINESS METRICS
# ==================================================

def prepare_metrics(df):

    print("Preparing business metrics...")

    metric_columns = [
        "gross_sales",
        "net_revenue_proxy",
        "cancellation_value",
        "total_orders",
        "units_sold"
    ]

    for column in metric_columns:

        if column not in df.columns:
            raise ValueError(
                f"Required metric missing: {column}"
            )

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

        if df[column].isna().any():
            raise ValueError(
                f"Missing or invalid values in {column}"
            )

    # Cancellation value as a proportion of
    # gross sales plus cancellation value.

    denominator = (
        df["gross_sales"] + df["cancellation_value"]
    )

    df["cancellation_rate"] = np.where(
        denominator > 0,
        df["cancellation_value"] / denominator,
        np.nan
    )

    return df


# ==================================================
# 4. CALCULATE ROLLING STATISTICS
# ==================================================

def calculate_statistics(series):

    history = series.shift(1).rolling(
        window=WINDOW_SIZE,
        min_periods=MIN_PERIODS
    )

    rolling_mean = history.mean()

    rolling_std = history.std(ddof=0)

    rolling_median = history.median()

    rolling_mad = history.apply(
        lambda values: np.median(
            np.abs(values - np.median(values))
        ),
        raw=True
    )

    return (
        rolling_mean,
        rolling_std,
        rolling_median,
        rolling_mad
    )


# ==================================================
# 5. DETECT ANOMALIES
# ==================================================

def detect_anomalies(df):

    print("Running anomaly detection...")

    metrics = [
        "gross_sales",
        "net_revenue_proxy",
        "cancellation_value",
        "total_orders",
        "units_sold",
        "cancellation_rate"
    ]

    results = []

    for metric in metrics:

        series = df[metric].astype(float)

        (
            rolling_mean,
            rolling_std,
            rolling_median,
            rolling_mad
        ) = calculate_statistics(series)

        # Standard z-score
        z_score = (
            (series - rolling_mean) / rolling_std
        ).replace([np.inf, -np.inf], np.nan)

        # Robust z-score
        robust_z = (
            0.6745 * (series - rolling_median)
            / rolling_mad.replace(0, np.nan)
        ).replace([np.inf, -np.inf], np.nan)

        standard_flag = z_score.abs() >= Z_THRESHOLD

        robust_flag = robust_z.abs() >= ROBUST_Z_THRESHOLD

        anomaly_flag = (
            standard_flag | robust_flag
        ).fillna(False)

        for index in df.index[anomaly_flag]:

            z_value = z_score.loc[index]
            robust_value = robust_z.loc[index]

            scores = [
                abs(value)
                for value in [z_value, robust_value]
                if pd.notna(value)
            ]

            anomaly_score = max(scores)

            if anomaly_score >= 5:
                severity = "Critical"

            elif anomaly_score >= 4:
                severity = "High"

            else:
                severity = "Medium"

            observed = series.loc[index]
            baseline = rolling_median.loc[index]

            if observed > baseline:
                direction = "Spike"

            elif observed < baseline:
                direction = "Drop"

            else:
                direction = "Deviation"

            results.append({

                "anomaly_date": df.loc[
                    index, "sales_date"
                ],

                "metric": metric,

                "observed_value": observed,

                "expected_value": baseline,

                "standard_z_score": z_value,

                "robust_z_score": robust_value,

                "anomaly_score": anomaly_score,

                "direction": direction,

                "severity": severity,

                "detection_method": (
                    "Standard Z-score"
                    if standard_flag.loc[index]
                    else "Robust Z-score"
                )

            })

    return pd.DataFrame(results)


# ==================================================
# 6. SAVE ANOMALY RESULTS
# ==================================================

def save_results(results):

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    results.to_csv(
        OUTPUT_FILE,
        index=False
    )

    print(f"Anomaly results saved: {OUTPUT_FILE}")


# ==================================================
# 7. MAIN EXECUTION
# ==================================================

def main():

    print("\n================================")
    print("ANOMALY DETECTION STARTED")
    print("================================")

    df = load_data()

    df = prepare_metrics(df)

    results = detect_anomalies(df)

    save_results(results)

    print("\n================================")
    print("ANOMALY DETECTION COMPLETED")
    print("================================")

    print(f"Input records: {len(df):,}")

    print(f"Detected anomalies: {len(results):,}")

    if not results.empty:

        print("\nSeverity breakdown:")

        print(
            results["severity"]
            .value_counts()
            .to_string()
        )

        print("\nDetected anomaly examples:")

        print(
            results.head(10).to_string(index=False)
        )

    else:

        print("No anomalies detected using current thresholds.")


if __name__ == "__main__":
    main()
