"""Tests avec une vraie base PostgreSQL. Ignorés si TEST_DATABASE_URL n'est pas défini."""
import os

import pandas as pd
import psycopg
import pytest
from fastapi.testclient import TestClient

from anomaly_pipeline import db
from anomaly_pipeline.api import app, get_conn
from anomaly_pipeline.transform import clean

URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL absent")


@pytest.fixture
def conn():
    with psycopg.connect(URL) as c:
        c.execute("CREATE SCHEMA it; SET search_path TO it")
        yield c
        c.rollback()  # rien ne reste dans la base


def load(conn, value):
    raw = pd.DataFrame({"timestamp": ["2024-01-01 00:00", "2024-01-01 00:05"], "value": value})
    df, report = clean(raw)
    db.load_series(
        conn, "demo", "dev", df, [("2024-01-01 00:00", "2024-01-01 01:00")], report
    )
    conn.execute("DROP TABLE staging")


def test_reload_updates_without_duplicates(conn):
    db.init_schema(conn)
    load(conn, [1, 2])
    load(conn, [1, 9])
    assert conn.execute("SELECT array_agg(value ORDER BY ts) FROM measurements").fetchone()[0] == [
        1, 9,
    ]
    assert conn.execute("SELECT count(*) FROM incidents").fetchone()[0] == 1
    assert conn.execute("SELECT count(*) FROM load_audit").fetchone()[0] == 2


def test_api(conn):
    db.init_schema(conn)
    load(conn, [1, 2])
    conn.execute(
        """INSERT INTO alerts SELECT id, 'robust_zscore', '2024-01-01 00:05', '2024-01-01 00:05', 7
           FROM series"""
    )
    app.dependency_overrides[get_conn] = lambda: conn
    try:
        client = TestClient(app)
        assert client.get("/health").json() == {"status": "ok"}
        body = client.get("/series/demo/alerts").json()
        assert len(body) == 1 and body[0]["is_true_alert"] is True
        assert client.get("/series/inconnue/alerts").status_code == 404
        assert client.get("/series/demo/alerts?limit=0").status_code == 422
    finally:
        app.dependency_overrides.clear()
