"""Transform : nettoyage, contrôle qualité et mise sur une grille régulière."""
from dataclasses import asdict, dataclass

import pandas as pd

from .config import FREQ


@dataclass
class QualityReport:
    rows_read: int
    invalid: int
    duplicates: int
    missing_slots: int

    def as_dict(self) -> dict:
        return asdict(self)


def clean(raw: pd.DataFrame) -> tuple[pd.DataFrame, QualityReport]:
    """Retourne une mesure par pas de 5 min. Les trous restent à NULL : ils ne sont pas inventés."""
    missing = {"timestamp", "value"} - set(raw.columns)
    if missing:
        raise ValueError(f"Colonnes manquantes : {sorted(missing)}")

    df = pd.DataFrame(
        {
            "ts": pd.to_datetime(raw["timestamp"], errors="coerce"),
            "value": pd.to_numeric(raw["value"], errors="coerce"),
        }
    )
    valid = df.dropna()
    if valid.empty:
        raise ValueError("Aucune mesure exploitable")
    slots = valid.assign(ts=valid["ts"].dt.floor(FREQ))
    series = slots.groupby("ts")["value"].mean().sort_index()
    grid = series.asfreq(FREQ)

    report = QualityReport(
        rows_read=len(raw),
        invalid=len(df) - len(valid),
        duplicates=len(valid) - len(series),
        missing_slots=int(grid.isna().sum()),
    )
    return grid.rename("value").rename_axis("ts").reset_index(), report
