"""Load : accès PostgreSQL. Tous les chargements sont rejouables sans créer de doublons."""
import os
from pathlib import Path

import pandas as pd
import psycopg

from .config import DATABASE_URL

SQL_DIR = Path(os.getenv("SQL_DIR", Path(__file__).resolve().parents[2] / "sql"))


def connect() -> psycopg.Connection:
    return psycopg.connect(DATABASE_URL)


def init_schema(conn: psycopg.Connection) -> None:
    conn.execute((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))


def load_series(conn, name: str, split: str, df: pd.DataFrame, incidents: list, report) -> None:
    series_id = conn.execute(
        """INSERT INTO series (name, split) VALUES (%s, %s)
           ON CONFLICT (name) DO UPDATE SET split = EXCLUDED.split RETURNING id""",
        (name, split),
    ).fetchone()[0]

    # COPY vers une table temporaire puis upsert : rapide et idempotent.
    conn.execute("CREATE TEMP TABLE staging (ts TIMESTAMP, value FLOAT8) ON COMMIT DROP")
    with conn.cursor().copy("COPY staging FROM STDIN") as copy:
        for ts, value in zip(df["ts"], df["value"], strict=True):
            copy.write_row((ts.to_pydatetime(), None if pd.isna(value) else float(value)))
    conn.execute(
        """INSERT INTO measurements SELECT %s, ts, value FROM staging
           ON CONFLICT (series_id, ts) DO UPDATE SET value = EXCLUDED.value""",
        (series_id,),
    )
    conn.execute("DELETE FROM incidents WHERE series_id = %s", (series_id,))
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO incidents VALUES (%s, %s, %s)", [(series_id, a, b) for a, b in incidents]
        )
    conn.execute(
        """INSERT INTO load_audit (series_id, rows_read, invalid, duplicates, missing_slots)
           VALUES (%s, %s, %s, %s, %s)""",
        (series_id, *report.as_dict().values()),
    )


def query(conn, sql: str, params: tuple = ()) -> pd.DataFrame:
    cur = conn.execute(sql, params)
    return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
