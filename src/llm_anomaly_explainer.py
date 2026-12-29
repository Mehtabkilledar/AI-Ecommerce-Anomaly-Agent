
import os
import json
import time
import psycopg

from datetime import date, datetime
from decimal import Decimal

from dotenv import load_dotenv
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from google import genai
from google.genai import types


# --------------------------------------------------
# 1. CONFIGURATION
# --------------------------------------------------

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

MAX_ANOMALIES_PER_RUN = 50

MAX_RETRIES = 3
RETRY_BASE_SECONDS = 2

DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "dbname": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
}


# --------------------------------------------------
# 2. STRUCTURED OUTPUT SCHEMA
# --------------------------------------------------

EXPLANATION_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "explanation_summary": {
            "type": "STRING"
        },
        "business_impact": {
            "type": "STRING"
        },
        "possible_causes": {
            "type": "ARRAY",
            "items": {
                "type": "STRING"
            }
        },
        "recommended_checks": {
            "type": "ARRAY",
            "items": {
                "type": "STRING"
            }
        },
        "evidence_limitations": {
            "type": "STRING"
        },
        "confidence": {
            "type": "STRING",
            "enum": ["Low", "Medium", "High"]
        }
    },
    "required": [
        "explanation_summary",
        "business_impact",
        "possible_causes",
        "recommended_checks",
        "evidence_limitations",
        "confidence"
    ],
    "additionalProperties": False
}


REQUIRED_FIELDS = [
    "explanation_summary",
    "business_impact",
    "possible_causes",
    "recommended_checks",
    "evidence_limitations",
    "confidence"
]


# --------------------------------------------------
# 3. CUSTOM ERRORS
# --------------------------------------------------

class QuotaExhaustedError(Exception):
    """Raised when the Gemini API quota is exhausted."""
    pass


# --------------------------------------------------
# 4. CONFIGURATION VALIDATION
# --------------------------------------------------

def validate_configuration():

    if not API_KEY:
        raise ValueError(
            "GEMINI_API_KEY is missing from the .env file."
        )

    required_db_values = [
        "host",
        "port",
        "dbname",
        "user",
        "password"
    ]

    missing = [
        key for key in required_db_values
        if not DB_CONFIG.get(key)
    ]

    if missing:
        raise ValueError(
            "Missing database configuration: "
            + ", ".join(missing)
        )


# --------------------------------------------------
# 5. DATABASE CONNECTION
# --------------------------------------------------

def get_connection():

    return psycopg.connect(
        **DB_CONFIG,
        row_factory=dict_row
    )


# --------------------------------------------------
# 6. FETCH ONLY PENDING ANOMALIES
# --------------------------------------------------

def fetch_pending_anomalies(conn):

    query = """
        SELECT
            a.anomaly_id,
            a.anomaly_date,
            a.metric,
            a.observed_value,
            a.expected_value,
            a.standard_z_score,
            a.robust_z_score,
            a.anomaly_score,
            a.direction,
            a.severity,
            a.detection_method,

            d.gross_sales,
            d.net_revenue_proxy,
            d.cancellation_value,
            d.return_credit_value,
            d.total_orders,
            d.unique_customers,
            d.units_sold

        FROM monitoring.anomaly_results AS a

        LEFT JOIN analytics.vw_daily_sales AS d
            ON a.anomaly_date = d.sales_date

        WHERE NOT EXISTS (
            SELECT 1
            FROM monitoring.anomaly_explanations AS e
            WHERE e.anomaly_id = a.anomaly_id
        )

        ORDER BY
            CASE a.severity
                WHEN 'Critical' THEN 1
                WHEN 'High' THEN 2
                WHEN 'Medium' THEN 3
                ELSE 4
            END,
            a.anomaly_date DESC,
            a.anomaly_id

        LIMIT %s;
    """

    with conn.cursor() as cur:
        cur.execute(query, (MAX_ANOMALIES_PER_RUN,))
        return cur.fetchall()


# --------------------------------------------------
# 7. PREPARE DATABASE EVIDENCE
# --------------------------------------------------

def prepare_evidence(record):

    evidence = {}

    for key, value in record.items():

        if isinstance(value, (date, datetime)):
            evidence[key] = value.isoformat()

        elif isinstance(value, Decimal):
            evidence[key] = float(value)

        else:
            evidence[key] = value

    return evidence


# --------------------------------------------------
# 8. VALIDATE GEMINI RESPONSE
# --------------------------------------------------

def validate_explanation(explanation):

    if not isinstance(explanation, dict):
        raise ValueError("Gemini response must be a JSON object.")

    missing_fields = [
        field for field in REQUIRED_FIELDS
        if field not in explanation
    ]

    if missing_fields:
        raise ValueError(
            "Missing output fields: "
            + ", ".join(missing_fields)
        )

    string_fields = [
        "explanation_summary",
        "business_impact",
        "evidence_limitations"
    ]

    for field in string_fields:

        if not isinstance(explanation[field], str):
            raise ValueError(
                f"{field} must be a string."
            )

        if not explanation[field].strip():
            raise ValueError(
                f"{field} cannot be empty."
            )

    if explanation["confidence"] not in [
        "Low", "Medium", "High"
    ]:
        raise ValueError("Invalid confidence value.")

    for field in [
        "possible_causes",
        "recommended_checks"
    ]:

        if not isinstance(explanation[field], list):
            raise ValueError(f"{field} must be a list.")

        if not all(
            isinstance(item, str) and item.strip()
            for item in explanation[field]
        ):
            raise ValueError(
                f"{field} must contain non-empty strings."
            )

    return explanation


# --------------------------------------------------
# 9. API ERROR CLASSIFICATION
# --------------------------------------------------

def get_error_code(error):

    code = getattr(error, "code", None)

    if code is None:
        code = getattr(error, "status_code", None)

    try:
        return int(code)
    except (TypeError, ValueError):
        return None


def is_quota_exhausted(error):

    message = str(error).lower()

    quota_phrases = [
        "quota exceeded",
        "quota has been exceeded",
        "daily limit",
        "per day",
        "free_tier",
        "limit: 0",
        "billing",
        "check your plan and billing"
    ]

    return any(
        phrase in message
        for phrase in quota_phrases
    )


def is_retryable_error(error):

    if isinstance(error, (TimeoutError, ConnectionError)):
        return True

    code = get_error_code(error)

    if code in [408, 500, 502, 503, 504]:
        return True

    if code == 429:
        return not is_quota_exhausted(error)

    return False


# --------------------------------------------------
# 10. GENERATE EXPLANATION USING GEMINI
# --------------------------------------------------

def generate_explanation(record, client):

    evidence = prepare_evidence(record)

    system_prompt = """
You are an experienced e-commerce business data analyst.

Analyze the supplied anomaly using only the supplied evidence.

Rules:

1. Explain what changed and how it differs from the expected value.
2. Explain the possible business impact.
3. List possible causes as hypotheses, not confirmed facts.
4. Never claim fraud, payment failure, website outage,
   or another root cause without supporting evidence.
5. Recommend practical checks an analyst should perform.
6. State limitations when the available data cannot confirm
   the root cause.
7. Do not invent figures or external information.
8. Keep explanations concise and meaningful.
9. Distinguish observed facts from possible explanations.
10. Return only the requested structured JSON fields.

Important dataset limitations:

- The dataset contains transaction records, not website traffic.
- It does not establish payment settlement or refund completion.
- Negative quantities are return/credit indicators, not proof
  that a customer received a refund.
- An anomaly is a statistical signal, not proof of fraud.
"""

    user_prompt = (
        "Analyze this e-commerce anomaly using the evidence below.\n\n"
        + json.dumps(
            evidence,
            separators=(",", ":"),
            default=str
        )
    )

    last_error = None

    for attempt in range(1, MAX_RETRIES + 1):

        try:

            response = client.models.generate_content(

                model=MODEL_NAME,

                contents=user_prompt,

                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    response_mime_type="application/json",
                    response_json_schema=EXPLANATION_SCHEMA,
                    temperature=0.1,
                    max_output_tokens=800
                )
            )

            response_text = response.text

            if not response_text:
                raise ValueError(
                    "Gemini returned an empty response."
                )

            explanation = json.loads(response_text)

            return validate_explanation(explanation)

        except Exception as error:

            last_error = error

            if is_quota_exhausted(error):
                raise QuotaExhaustedError(
                    f"Gemini API quota exhausted: {error}"
                ) from error

            if not is_retryable_error(error):
                raise

            if attempt == MAX_RETRIES:
                break

            wait_seconds = RETRY_BASE_SECONDS * (2 ** (attempt - 1))

            print(
                f"Temporary API error. "
                f"Retrying in {wait_seconds} seconds "
                f"({attempt}/{MAX_RETRIES})..."
            )

            time.sleep(wait_seconds)

    raise RuntimeError(
        f"Gemini API failed after {MAX_RETRIES} attempts: "
        f"{last_error}"
    )


# --------------------------------------------------
# 11. SAVE EXPLANATION TO POSTGRESQL
# --------------------------------------------------

def save_explanation(conn, anomaly_id, explanation):

    query = """
        INSERT INTO monitoring.anomaly_explanations (
            anomaly_id,
            explanation_summary,
            business_impact,
            possible_causes,
            recommended_checks,
            evidence_limitations,
            confidence,
            model_name
        )
        VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s
        )
        ON CONFLICT (anomaly_id)
        DO NOTHING;
    """

    values = (
        anomaly_id,
        explanation["explanation_summary"],
        explanation["business_impact"],
        Jsonb(explanation["possible_causes"]),
        Jsonb(explanation["recommended_checks"]),
        explanation["evidence_limitations"],
        explanation["confidence"],
        MODEL_NAME
    )

    with conn.transaction():

        with conn.cursor() as cur:

            cur.execute(query, values)

            return cur.rowcount == 1


# --------------------------------------------------
# 12. MAIN PIPELINE
# --------------------------------------------------

def main():

    print("\n======================================")
    print(" E-COMMERCE ANOMALY EXPLANATION AGENT")
    print("======================================")

    validate_configuration()

    print(f"Model: {MODEL_NAME}")
    print(f"Maximum anomalies per run: {MAX_ANOMALIES_PER_RUN}")

    client = genai.Client(api_key=API_KEY)

    successful = 0
    failed = 0
    skipped = 0
    total_time = 0.0
    total = 0

    pipeline_start = time.perf_counter()

    try:

        with get_connection() as conn:

            pending = fetch_pending_anomalies(conn)

            total = len(pending)

            print(f"\nPending anomalies found: {total}")

            if total == 0:
                print("No pending anomalies found.")
                return

            print("\nStarting Gemini explanation generation...\n")

            for index, record in enumerate(pending, start=1):

                anomaly_id = record["anomaly_id"]

                print(
                    f"\nProcessing {index}/{total}"
                    f" | Anomaly ID: {anomaly_id}"
                )

                start_time = time.perf_counter()

                try:

                    explanation = generate_explanation(
                        record,
                        client
                    )

                    saved = save_explanation(
                        conn,
                        anomaly_id,
                        explanation
                    )

                    elapsed = time.perf_counter() - start_time
                    total_time += elapsed

                    if saved:
                        successful += 1
                        print("Explanation generated and saved.")

                    else:
                        skipped += 1
                        print("Already exists. Skipped.")

                    print(
                        f"Processing time: {elapsed:.2f} seconds"
                    )

                except QuotaExhaustedError as error:

                    print(f"\nSTOPPING BATCH: {error}")
                    print(
                        "Saved explanations are preserved. "
                        "Run again when API quota is available."
                    )
                    break

                except Exception as error:

                    failed += 1

                    print(
                        f"Failed anomaly {anomaly_id}: {error}"
                    )

                print(
                    f"Successful: {successful}"
                    f" | Failed: {failed}"
                    f" | Skipped: {skipped}"
                )

    finally:
        client.close()

    total_elapsed = time.perf_counter() - pipeline_start

    processed = successful + failed + skipped

    print("\n======================================")
    print(" GEMINI PIPELINE SUMMARY")
    print("======================================")

    print(f"Model: {MODEL_NAME}")
    print(f"Total fetched: {total}")
    print(f"Successful: {successful}")
    print(f"Failed: {failed}")
    print(f"Skipped: {skipped}")

    if processed > 0:
        print(
            "Average processing time: "
            f"{total_time / processed:.2f} seconds"
        )
    else:
        print("Average processing time: N/A")

    print(
        f"Total pipeline time: {total_elapsed / 60:.2f} minutes"
    )

    print("======================================")
    print("PIPELINE EXECUTION FINISHED")
    print("======================================")


# --------------------------------------------------
# 13. EXECUTION
# --------------------------------------------------

if __name__ == "__main__":
    try:
        main()

    except Exception as error:
        print(f"\nPipeline setup error: {error}")
