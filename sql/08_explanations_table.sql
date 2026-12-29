
CREATE TABLE IF NOT EXISTS monitoring.anomaly_explanations (

    explanation_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    anomaly_id BIGINT NOT NULL UNIQUE,

    explanation_summary TEXT NOT NULL,

    business_impact TEXT NOT NULL,

    possible_causes JSONB NOT NULL,

    recommended_checks JSONB NOT NULL,

    evidence_limitations TEXT NOT NULL,

    confidence TEXT NOT NULL,

    model_name TEXT NOT NULL,

    generated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_explanation_anomaly
        FOREIGN KEY (anomaly_id)
        REFERENCES monitoring.anomaly_results(anomaly_id)
        ON DELETE CASCADE,

    CONSTRAINT chk_explanation_confidence
        CHECK (confidence IN ('Low', 'Medium', 'High'))
);

----inspection of data----

SELECT
    COUNT(*) AS total_explanations
FROM monitoring.anomaly_explanations;

---------------
SELECT
    a.anomaly_id,
    a.anomaly_date,
    a.metric,
    a.severity,
    e.explanation_summary,
    e.business_impact,
    e.possible_causes,
    e.recommended_checks,
    e.evidence_limitations,
    e.confidence,
    e.model_name
FROM monitoring.anomaly_results a
JOIN monitoring.anomaly_explanations e
    ON a.anomaly_id = e.anomaly_id
ORDER BY a.anomaly_date DESC
LIMIT 10;

----------
SELECT
    COUNT(*) AS total_anomalies,
    COUNT(e.explanation_id) AS explained_anomalies,
    COUNT(*) - COUNT(e.explanation_id) AS pending_explanations
FROM monitoring.anomaly_results a
LEFT JOIN monitoring.anomaly_explanations e
    ON a.anomaly_id = e.anomaly_id;


----------------------
SELECT
    a.severity,
    COUNT(*) AS total_anomalies,
    COUNT(e.anomaly_id) AS explained,
    COUNT(*) - COUNT(e.anomaly_id) AS pending
FROM monitoring.anomaly_results a
LEFT JOIN monitoring.anomaly_explanations e
    ON a.anomaly_id = e.anomaly_id
GROUP BY a.severity
ORDER BY a.severity;
