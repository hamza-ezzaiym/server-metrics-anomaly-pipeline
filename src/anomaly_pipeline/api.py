"""API REST en lecture seule sur les résultats du pipeline."""
from datetime import datetime
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query

from . import db

app = FastAPI(title="Server Metrics Anomaly API", version="1.0.0")


def get_conn():
    with db.connect() as conn:
        yield conn


Conn = Annotated[object, Depends(get_conn)]


@app.get("/health")
def health(conn: Conn) -> dict:
    conn.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/series")
def list_series(conn: Conn) -> list[dict]:
    return db.query(conn, "SELECT name, split FROM series ORDER BY name").to_dict("records")


@app.get("/evaluations")
def evaluations(conn: Conn) -> list[dict]:
    return db.query(conn, "SELECT * FROM evaluations ORDER BY f1 DESC").to_dict("records")


@app.get("/series/{name}/alerts")
def alerts(
    name: str,
    conn: Conn,
    detector: Literal["robust_zscore", "isolation_forest"] = "robust_zscore",
    since: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[dict]:
    if db.query(conn, "SELECT 1 AS x FROM series WHERE name = %s", (name,)).empty:
        raise HTTPException(404, "Série inconnue")
    return db.query(
        conn,
        """SELECT starts_at, ends_at, max_score, is_true_alert FROM alert_details
           WHERE name = %s AND detector = %s AND starts_at >= COALESCE(%s::timestamp, '-infinity')
           ORDER BY starts_at LIMIT %s""",
        (name, detector, since, limit),
    ).to_dict("records")
