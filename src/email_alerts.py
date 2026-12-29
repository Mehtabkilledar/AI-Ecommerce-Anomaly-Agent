
import os
import sys
import html
import smtplib

from datetime import datetime
from email.message import EmailMessage
from recipients import RECIPIENTS

import psycopg2
from psycopg2.extras import RealDictCursor

from dotenv import load_dotenv


# --------------------------------------------------
# 1. LOAD ENVIRONMENT VARIABLES
# --------------------------------------------------

load_dotenv()

DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))

SMTP_USERNAME = os.getenv("SMTP_USERNAME")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")

ALERT_FROM_EMAIL = os.getenv("ALERT_FROM_EMAIL")
ALERT_TO_EMAIL = os.getenv("ALERT_TO_EMAIL")


# --------------------------------------------------
# 2. VALIDATE CONFIGURATION
# --------------------------------------------------

required_variables = {
    "DB_HOST": DB_HOST,
    "DB_NAME": DB_NAME,
    "DB_USER": DB_USER,
    "DB_PASSWORD": DB_PASSWORD,
    "SMTP_USERNAME": SMTP_USERNAME,
    "SMTP_PASSWORD": SMTP_PASSWORD,
    "ALERT_FROM_EMAIL": ALERT_FROM_EMAIL,
    "ALERT_TO_EMAIL": ALERT_TO_EMAIL,
}

missing_variables = [
    name
    for name, value in required_variables.items()
    if not value
]

if missing_variables:
    raise ValueError(
        "Missing environment variables: "
        + ", ".join(missing_variables)
    )


# --------------------------------------------------
# 3. DATABASE CONNECTION
# --------------------------------------------------

def connect_database():

    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD
    )


# --------------------------------------------------
# 4. FORMAT VALUES FOR EMAIL
# --------------------------------------------------

def safe_text(value):

    if value is None:
        return "Not available"

    if isinstance(value, (list, tuple)):

        if not value:
            return "Not available"

        return "\n".join(
            f"- {item}" for item in value
        )

    if isinstance(value, dict):

        return "\n".join(
            f"- {key}: {val}"
            for key, val in value.items()
        )

    return str(value)


def escape_html(value):

    return html.escape(safe_text(value))


def format_number(value):

    if value is None:
        return "Not available"

    try:
        return f"{float(value):,.2f}"

    except (ValueError, TypeError):
        return str(value)


def format_date(value):

    if isinstance(value, datetime):
        return value.strftime("%d %B %Y")

    return str(value)


# --------------------------------------------------
# 5. FETCH NEW CRITICAL AND HIGH ANOMALIES
# --------------------------------------------------

def fetch_pending_anomalies(conn):

    query = """
        SELECT

            a.anomaly_id,
            a.anomaly_date,
            a.metric,
            a.observed_value,
            a.expected_value,
            a.anomaly_score,
            a.direction,
            a.severity,
            a.detection_method,

            e.explanation_summary,
            e.business_impact,
            e.possible_causes,
            e.recommended_checks,
            e.evidence_limitations,
            e.confidence,
            e.model_name

        FROM monitoring.anomaly_results a

        LEFT JOIN monitoring.anomaly_explanations e
            ON a.anomaly_id = e.anomaly_id

        WHERE a.severity IN ('Critical', 'High')

        AND NOT EXISTS (

            SELECT 1

            FROM monitoring.email_alert_log l

            WHERE l.anomaly_id = a.anomaly_id::text

            AND l.recipient_email = %s

        )

        ORDER BY

            CASE a.severity
                WHEN 'Critical' THEN 1
                WHEN 'High' THEN 2
                ELSE 3
            END,

            a.anomaly_date DESC,
            a.anomaly_id DESC;
    """

    with conn.cursor(cursor_factory=RealDictCursor) as cur:

        cur.execute(query, (ALERT_TO_EMAIL,))

        return cur.fetchall()


# --------------------------------------------------
# 6. GENERATE HTML EMAIL
# --------------------------------------------------

def generate_email_html(anomalies):

    rows = []

    for anomaly in anomalies:

        severity = anomaly["severity"]

        if severity == "Critical":
            severity_color = "#dc2626"
        else:
            severity_color = "#ea580c"

        row = f"""
        <tr>

            <td>{escape_html(anomaly['anomaly_id'])}</td>

            <td>{escape_html(format_date(anomaly['anomaly_date']))}</td>

            <td>{escape_html(anomaly['metric'])}</td>

            <td style="color:{severity_color};font-weight:bold;">
                {escape_html(severity)}
            </td>

            <td>{escape_html(anomaly['direction'])}</td>

            <td>{escape_html(format_number(anomaly['observed_value']))}</td>

            <td>{escape_html(format_number(anomaly['expected_value']))}</td>

            <td>{escape_html(format_number(anomaly['anomaly_score']))}</td>

        </tr>
        """

        rows.append(row)

    anomaly_rows = "".join(rows)

    explanation_sections = []

    for anomaly in anomalies:

        explanation = escape_html(
            anomaly["explanation_summary"]
        )

        impact = escape_html(
            anomaly["business_impact"]
        )

        causes = escape_html(
            anomaly["possible_causes"]
        ).replace("\n", "<br>")

        checks = escape_html(
            anomaly["recommended_checks"]
        ).replace("\n", "<br>")

        limitations = escape_html(
            anomaly["evidence_limitations"]
        )

        confidence = escape_html(
            anomaly["confidence"]
        )

        model = escape_html(
            anomaly["model_name"]
        )

        section = f"""
        <div style="
            border:1px solid #dddddd;
            padding:16px;
            margin-top:18px;
            border-radius:8px;
        ">

            <h3>
                Anomaly ID: {escape_html(anomaly['anomaly_id'])}
            </h3>

            <h4>AI Explanation</h4>
            <p>{explanation}</p>

            <h4>Potential Business Impact</h4>
            <p>{impact}</p>

            <h4>Possible Causes</h4>
            <p>{causes}</p>

            <h4>Recommended Investigation Checks</h4>
            <p>{checks}</p>

            <h4>Evidence Limitations</h4>
            <p>{limitations}</p>

            <p>
                <b>AI Confidence:</b> {confidence}<br>
                <b>Model:</b> {model}
            </p>

        </div>
        """

        explanation_sections.append(section)

    explanation_html = "".join(explanation_sections)

    critical_count = sum(
        1 for a in anomalies
        if a["severity"] == "Critical"
    )

    high_count = sum(
        1 for a in anomalies
        if a["severity"] == "High"
    )

    return f"""
    <html>

    <body style="
        font-family:Arial,sans-serif;
        color:#222222;
        line-height:1.6;
    ">

        <div style="
            background:#172554;
            color:white;
            padding:20px;
        ">

            <h2>E-Commerce Anomaly Alert</h2>

            <p>AI-Powered Business Monitoring System</p>

        </div>

        <h3>New Anomalies Detected</h3>

        <p>
            Your anomaly monitoring system detected
            {len(anomalies)} new important anomalies.
        </p>

        <p>
            <b>Critical:</b> {critical_count}<br>
            <b>High:</b> {high_count}
        </p>

        <h3>Anomaly Summary</h3>

        <table border="1" cellpadding="8"
            cellspacing="0"
            style="border-collapse:collapse;width:100%;">

            <tr style="background:#eeeeee;">

                <th>ID</th>
                <th>Date</th>
                <th>Metric</th>
                <th>Severity</th>
                <th>Direction</th>
                <th>Observed</th>
                <th>Expected</th>
                <th>Score</th>

            </tr>

            {anomaly_rows}

        </table>

        <h2>AI-Generated Investigation Details</h2>

        {explanation_html}

        <p style="margin-top:25px;color:#666666;">

            This notification was generated automatically
            by the AI-Powered E-Commerce Anomaly Monitoring System.

        </p>

        <p style="color:#666666;">

            AI-generated explanations are possible interpretations,
            not confirmed root causes.

        </p>

    </body>

    </html>
    """


# --------------------------------------------------
# 7. SEND EMAIL
# --------------------------------------------------

def send_email(anomalies):

    critical_count = sum(
        1 for a in anomalies
        if a["severity"] == "Critical"
    )

    high_count = sum(
        1 for a in anomalies
        if a["severity"] == "High"
    )

    subject = (
        f"E-commerce Anomaly Alert: "
        f"{len(anomalies)} New Anomalies "
        f"({critical_count} Critical, {high_count} High)"
    )

    html_content = generate_email_html(anomalies)

    plain_content = (
        "New Critical and High anomalies were detected.\n"
        f"Total anomalies: {len(anomalies)}\n"
        f"Critical: {critical_count}\n"
        f"High: {high_count}\n\n"
        "Please view this email in an HTML-capable email client "
        "for the complete investigation details."
    )

    message = EmailMessage()

    message["Subject"] = subject
    message["From"] = ALERT_FROM_EMAIL
    message["To"] = ALERT_TO_EMAIL

    message.set_content(plain_content)

    message.add_alternative(
        html_content,
        subtype="html"
    )

    print("Connecting to Gmail SMTP...")

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:

        server.ehlo()
        server.starttls()
        server.ehlo()

        server.login(
            SMTP_USERNAME,
            SMTP_PASSWORD
        )

        server.send_message(message)

    print("Email sent successfully.")


# --------------------------------------------------
# 8. LOG SUCCESSFULLY EMAILED ANOMALIES
# --------------------------------------------------

def record_sent_alerts(conn, anomalies):

    query = """
        INSERT INTO monitoring.email_alert_log
        (
            anomaly_id,
            recipient_email,
            sent_at
        )

        VALUES (%s, %s, NOW())

        ON CONFLICT (anomaly_id, recipient_email)
        DO NOTHING;
    """

    with conn.cursor() as cur:

        for anomaly in anomalies:

            cur.execute(
                query,
                (
                    str(anomaly["anomaly_id"]),
                    ALERT_TO_EMAIL
                )
            )

    conn.commit()

    print("Email alert history updated.")


# --------------------------------------------------
# 9. MAIN EXECUTION
# --------------------------------------------------

def main():

    conn = None

    try:

        print("\nStarting email alert pipeline...")

        conn = connect_database()

        print("PostgreSQL connection successful.")

        anomalies = fetch_pending_anomalies(conn)

        print(
            f"New Critical/High anomalies found: "
            f"{len(anomalies)}"
        )

        if not anomalies:

            print("No new email alerts to send.")

            return

        send_email(anomalies)

        record_sent_alerts(conn, anomalies)

        print("\nEmail alert pipeline completed successfully.")

    except Exception as error:

        if conn:
            conn.rollback()

        print("\nEmail alert pipeline failed:")
        print(error)

        sys.exit(1)

    finally:

        if conn:
            conn.close()

            print("Database connection closed.")


if __name__ == "__main__":

    main()
