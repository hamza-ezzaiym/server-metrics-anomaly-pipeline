"""Évaluation par incident : ce qui compte pour une astreinte, pas le point de mesure isolé."""
from dataclasses import dataclass

import numpy as np
import pandas as pd

MERGE_GAP = pd.Timedelta("1h")  # des points proches forment une seule alerte


@dataclass
class Result:
    detected: int = 0
    incidents: int = 0
    false_alerts: int = 0
    days: float = 0.0

    def __add__(self, other: "Result") -> "Result":
        return Result(
            self.detected + other.detected,
            self.incidents + other.incidents,
            self.false_alerts + other.false_alerts,
            self.days + other.days,
        )

    @property
    def recall(self) -> float:
        return self.detected / self.incidents if self.incidents else 0.0

    @property
    def precision(self) -> float:
        total = self.detected + self.false_alerts
        return self.detected / total if total else 0.0

    @property
    def f1(self) -> float:
        total = self.precision + self.recall
        return 2 * self.precision * self.recall / total if total else 0.0


def to_alerts(ts: pd.Series, flags: pd.Series) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    alerts: list[tuple[pd.Timestamp, pd.Timestamp]] = []
    for t in ts[flags]:
        if alerts and t - alerts[-1][1] <= MERGE_GAP:
            alerts[-1] = (alerts[-1][0], t)
        else:
            alerts.append((t, t))
    return alerts


def evaluate(ts: pd.Series, flags: pd.Series, incidents: list[tuple]) -> Result:
    windows = [(pd.Timestamp(a), pd.Timestamp(b)) for a, b in incidents]
    alerts = to_alerts(ts, flags)

    def overlap(a, b) -> bool:
        return a[0] <= b[1] and b[0] <= a[1]

    return Result(
        detected=sum(any(overlap(w, a) for a in alerts) for w in windows),
        incidents=len(windows),
        false_alerts=sum(not any(overlap(w, a) for w in windows) for a in alerts),
        days=(ts.iloc[-1] - ts.iloc[0]) / pd.Timedelta("1D"),
    )


def random_f1(series: list[tuple], n_alerts: int, skip: float, runs: int = 100) -> float:
    """F1 moyen d'autant d'alertes placées au hasard : un détecteur utile doit faire mieux."""
    rng = np.random.default_rng(0)
    scores = []
    for _ in range(runs):
        owner = rng.integers(0, len(series), n_alerts)
        total = Result()
        for k, (ts, windows) in enumerate(series):
            flags = pd.Series(False, index=ts.index)
            flags.iloc[rng.integers(int(len(ts) * skip), len(ts), (owner == k).sum())] = True
            total += evaluate(ts, flags, windows)
        scores.append(total.f1)
    return float(np.mean(scores))
