
CREATE TABLE IF NOT EXISTS monitoring.anomaly_results (
    anomaly_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    anomaly_date DATE NOT NULL,
    metric TEXT NOT NULL,

    observed_value NUMERIC(18, 4),
    expected_value NUMERIC(18, 4),

    standard_z_score NUMERIC(18, 4),
    robust_z_score NUMERIC(18, 4),

    anomaly_score NUMERIC(18, 4),

    direction TEXT,
    severity TEXT NOT NULL,
    detection_method TEXT,

    detected_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_anomaly_date_metric
        UNIQUE (anomaly_date, metric),

    CONSTRAINT chk_anomaly_severity
        CHECK (severity IN ('Medium', 'High', 'Critical')),

    CONSTRAINT chk_anomaly_direction
        CHECK (
            direction IS NULL
            OR direction IN ('High', 'Low')
        )
);
