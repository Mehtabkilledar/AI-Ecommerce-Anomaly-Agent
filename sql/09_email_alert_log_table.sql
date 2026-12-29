CREATE TABLE IF NOT EXISTS monitoring.email_alert_log
(
    anomaly_id TEXT NOT NULL,
    recipient_email TEXT NOT NULL,
    sent_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_email_alert_per_anomaly_recipient
    UNIQUE (anomaly_id, recipient_email)
);

SELECT *
FROM monitoring.email_alert_log;