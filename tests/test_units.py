import numpy as np
import pandas as pd
import pytest

from anomaly_pipeline.detect import DETECTORS, persistent, score
from anomaly_pipeline.evaluate import evaluate
from anomaly_pipeline.transform import clean


def test_clean_counts_every_problem_and_keeps_gaps():
    raw = pd.DataFrame(
        {
            "timestamp": ["2024-01-01 00:00", "2024-01-01 00:00", "oops", "2024-01-01 00:15"],
            "value": [1, 3, 5, 4],
        }
    )
    df, report = clean(raw)
    assert report.as_dict() == {
        "rows_read": 4, "invalid": 1, "duplicates": 1, "missing_slots": 2,
    }
    assert df["value"].iloc[0] == 2
    assert df["value"].isna().sum() == 2


def test_clean_rejects_missing_column():
    with pytest.raises(ValueError, match="value"):
        clean(pd.DataFrame({"timestamp": []}))


@pytest.fixture
def signal():
    values = np.random.default_rng(0).normal(50, 2, 2000)
    values[1500:1510] = 120
    return pd.Series(values)


@pytest.mark.parametrize("name", DETECTORS)
def test_detector_ranks_the_spike_first(name, signal):
    scores = score(name, signal)
    assert 1500 <= scores.idxmax() < 1512


@pytest.mark.parametrize("name", DETECTORS)
def test_detector_never_uses_the_future(name, signal):
    changed = signal.copy()
    changed.iloc[1000:] = 999
    raw = DETECTORS[name]
    # Même longueur, donc même période d'apprentissage : seul le futur diffère.
    pd.testing.assert_series_equal(raw(signal).iloc[:1000], raw(changed).iloc[:1000])


def test_evaluation_counts_incidents_not_points():
    ts = pd.Series(pd.date_range("2024-01-01", periods=288, freq="5min"))
    flags = pd.Series(False, index=ts.index)
    flags.iloc[[10, 11, 12, 200]] = True
    result = evaluate(ts, flags, [(ts[5], ts[20]), (ts[100], ts[110])])
    assert (result.detected, result.incidents, result.false_alerts) == (1, 2, 1)
    assert result.precision == result.recall == 0.5


def test_persistence_ignores_isolated_spike():
    scores = pd.Series([0.0, 9, 0, 9, 9, 9, 0])
    assert (persistent(scores, 3) > 5).tolist() == [False] * 5 + [True, False]
