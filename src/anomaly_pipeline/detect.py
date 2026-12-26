"""Deux détecteurs. Le score à l'instant t n'utilise que des mesures passées (pas de fuite)."""
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

WINDOW = 288  # 24 h de mesures toutes les 5 min
TRAIN_RATIO = 0.15  # début de chaque série, réservé à l'apprentissage


def robust_zscore(value: pd.Series) -> pd.Series:
    """Écart à la médiane des 24 h précédentes, rapporté à la dispersion interquartile."""
    past = value.shift(1).rolling(WINDOW, min_periods=WINDOW // 4)
    spread = (past.quantile(0.75) - past.quantile(0.25)) / 1.349
    # Plancher : sur une série plate, un écart infime donnerait un score infini.
    floor = np.maximum(past.std() * 0.5, value.abs().expanding().median() * 0.05)
    scale = np.maximum(spread, floor).replace(0, np.nan)
    return ((value - past.median()).abs() / scale).fillna(0.0)


def isolation_forest(value: pd.Series) -> pd.Series:
    """Isolation Forest appris sur le début de la série, puis appliqué à la suite."""
    filled = value.ffill()
    features = pd.DataFrame(
        {
            "value": filled,
            "delta": filled.diff(),
            "mean_1h": filled.rolling(12, min_periods=1).mean(),
            "std_1h": filled.rolling(12, min_periods=2).std(),
        }
    ).fillna(0.0)
    split = int(len(features) * TRAIN_RATIO)
    model = IsolationForest(n_estimators=100, random_state=42).fit(features.iloc[:split])
    return pd.Series(-model.score_samples(features), index=value.index).where(value.notna(), 0.0)


DETECTORS = {"robust_zscore": robust_zscore, "isolation_forest": isolation_forest}
GRIDS = {
    "robust_zscore": [3, 4, 5, 6, 8, 10, 15, 20, 30, 40, 60, 80],
    "isolation_forest": [0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80],
}
PERSISTENCE = [1, 2, 3, 6, 12]  # nombre de mesures consécutives exigées


def score(name: str, value: pd.Series) -> pd.Series:
    """Score d'anomalie, neutralisé sur la période d'apprentissage."""
    scores = DETECTORS[name](value)
    scores.iloc[: int(len(scores) * TRAIN_RATIO)] = 0.0
    return scores


def persistent(scores: pd.Series, points: int) -> pd.Series:
    """Garde le score le plus bas des dernières mesures : un pic isolé ne déclenche plus."""
    return scores.rolling(points, min_periods=points).min().fillna(0.0)
