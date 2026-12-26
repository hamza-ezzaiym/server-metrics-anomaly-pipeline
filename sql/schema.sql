CREATE TABLE IF NOT EXISTS series (
    id    SMALLINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name  TEXT NOT NULL UNIQUE,
    split TEXT NOT NULL CHECK (split IN ('dev', 'test'))
);

CREATE TABLE IF NOT EXISTS measurements (
    series_id SMALLINT  NOT NULL REFERENCES series ON DELETE CASCADE,
    ts        TIMESTAMP NOT NULL,
    value     DOUBLE PRECISION,  -- NULL = mesure absente de la source
    PRIMARY KEY (series_id, ts)
);

CREATE TABLE IF NOT EXISTS incidents (
    series_id SMALLINT  NOT NULL REFERENCES series ON DELETE CASCADE,
    starts_at TIMESTAMP NOT NULL,
    ends_at   TIMESTAMP NOT NULL CHECK (ends_at >= starts_at),
    PRIMARY KEY (series_id, starts_at)
);

CREATE TABLE IF NOT EXISTS alerts (
    series_id SMALLINT  NOT NULL REFERENCES series ON DELETE CASCADE,
    detector  TEXT      NOT NULL,
    starts_at TIMESTAMP NOT NULL,
    ends_at   TIMESTAMP NOT NULL,
    max_score DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (series_id, detector, starts_at)
);

CREATE TABLE IF NOT EXISTS evaluations (
    detector     TEXT PRIMARY KEY,
    threshold    DOUBLE PRECISION NOT NULL,
    persistence  INTEGER NOT NULL,
    dev_f1       DOUBLE PRECISION NOT NULL,
    detected     INTEGER NOT NULL,
    incidents    INTEGER NOT NULL,
    false_alerts INTEGER NOT NULL,
    precision    DOUBLE PRECISION NOT NULL,
    recall       DOUBLE PRECISION NOT NULL,
    f1           DOUBLE PRECISION NOT NULL,
    random_f1    DOUBLE PRECISION NOT NULL,  -- référence : alertes au hasard
    false_alerts_per_day DOUBLE PRECISION NOT NULL
);

CREATE TABLE IF NOT EXISTS load_audit (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    series_id     SMALLINT NOT NULL REFERENCES series ON DELETE CASCADE,
    loaded_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    rows_read     INTEGER NOT NULL,
    invalid       INTEGER NOT NULL,
    duplicates    INTEGER NOT NULL,
    missing_slots INTEGER NOT NULL
);

-- Chaque alerte, avec l'information : tombe-t-elle dans un incident réel ?
CREATE OR REPLACE VIEW alert_details AS
SELECT s.name, s.split, a.detector, a.starts_at, a.ends_at, a.max_score,
       EXISTS (
           SELECT 1 FROM incidents i
           WHERE i.series_id = a.series_id
             AND i.starts_at <= a.ends_at
             AND i.ends_at   >= a.starts_at
       ) AS is_true_alert
FROM alerts a
JOIN series s ON s.id = a.series_id;

CREATE OR REPLACE VIEW daily_stats AS
SELECT s.name, m.ts::date AS day,
       avg(m.value) AS avg_value,
       max(m.value) AS max_value,
       percentile_cont(0.95) WITHIN GROUP (ORDER BY m.value) AS p95_value,
       count(*) FILTER (WHERE m.value IS NULL) AS missing
FROM measurements m
JOIN series s ON s.id = m.series_id
GROUP BY s.name, m.ts::date;
