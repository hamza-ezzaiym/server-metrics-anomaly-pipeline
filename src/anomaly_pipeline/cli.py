"""Commandes : etl, detect, run (les deux)."""
import argparse
import logging

import pandas as pd

from . import db
from .config import SERIES
from .detect import GRIDS, PERSISTENCE, TRAIN_RATIO, persistent, score
from .evaluate import Result, evaluate, random_f1, to_alerts
from .extract import fetch_incidents, fetch_series
from .transform import clean

log = logging.getLogger("anomaly_pipeline")


def run_etl() -> None:
    with db.connect() as conn:
        db.init_schema(conn)
    for name, split in SERIES.items():
        df, report = clean(pd.read_csv(fetch_series(name)))
        with db.connect() as conn:  # une transaction par série : tout ou rien
            db.load_series(conn, name, split, df, fetch_incidents(name), report)
        log.info("%s : %s", name, report.as_dict())


def run_detection() -> None:
    with db.connect() as conn:
        series = db.query(conn, "SELECT id, name, split FROM series ORDER BY id")
        if series.empty:
            raise SystemExit("Base vide : lancer d'abord « anomaly-pipeline etl »")
        data = {}
        for row in series.itertuples():
            points = db.query(
                conn, "SELECT ts, value FROM measurements WHERE series_id = %s ORDER BY ts",
                (row.id,),
            ).astype({"value": float})
            windows = db.query(
                conn, "SELECT starts_at, ends_at FROM incidents WHERE series_id = %s", (row.id,)
            )
            data[row.id] = (row.split, points, list(windows.itertuples(index=False, name=None)))

        for detector, grid in GRIDS.items():
            raw = {i: score(detector, points["value"]) for i, (_, points, _) in data.items()}

            def total(split: str, scores: dict, threshold: float) -> Result:
                results = (
                    evaluate(points["ts"], scores[i] > threshold, windows)
                    for i, (s, points, windows) in data.items() if s == split
                )
                return sum(results, Result())

            best_f1, persistence, threshold, scores = -1.0, 0, 0.0, {}
            for k in PERSISTENCE:  # réglage sur les séries "dev" uniquement
                smoothed = {i: persistent(values, k) for i, values in raw.items()}
                for candidate in grid:
                    f1 = total("dev", smoothed, candidate).f1
                    if f1 > best_f1:
                        best_f1, persistence, threshold, scores = f1, k, candidate, smoothed
            dev, test = total("dev", scores, threshold), total("test", scores, threshold)
            held_out = [
                (i, points["ts"], windows)
                for i, (s, points, windows) in data.items() if s == "test"
            ]
            n_alerts = sum(len(to_alerts(ts, scores[i] > threshold)) for i, ts, _ in held_out)
            chance = random_f1([(ts, w) for _, ts, w in held_out], n_alerts, TRAIN_RATIO)
            save(conn, detector, threshold, persistence, dev, test, chance, data, scores)
            log.info(
                "%s seuil=%s persistance=%d | dev F1=%.2f | test : %d/%d incidents, "
                "%d fausses alertes, F1=%.2f (hasard : %.2f)",
                detector, threshold, persistence, dev.f1, test.detected, test.incidents,
                test.false_alerts, test.f1, chance,
            )


def save(conn, detector, threshold, persistence, dev, test, chance, data, scores) -> None:
    conn.execute("DELETE FROM alerts WHERE detector = %s", (detector,))
    conn.execute("DELETE FROM evaluations WHERE detector = %s", (detector,))
    for series_id, (_, points, _) in data.items():
        s, ts = scores[series_id], points["ts"]
        for start, end in to_alerts(ts, s > threshold):
            peak = float(s[(ts >= start) & (ts <= end)].max())
            conn.execute(
                "INSERT INTO alerts VALUES (%s, %s, %s, %s, %s)",
                (series_id, detector, start, end, peak),
            )
    conn.execute(
        "INSERT INTO evaluations VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (detector, threshold, persistence, dev.f1, test.detected, test.incidents,
         test.false_alerts, test.precision, test.recall, test.f1, chance,
         test.false_alerts / test.days),
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(prog="anomaly-pipeline")
    parser.add_argument("command", choices=["etl", "detect", "run"])
    command = parser.parse_args().command
    if command in ("etl", "run"):
        run_etl()
    if command in ("detect", "run"):
        run_detection()


if __name__ == "__main__":
    main()
