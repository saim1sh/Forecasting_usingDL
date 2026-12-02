"""Leakage and baseline checks for the notebook workflow; no model fitting."""
import numpy as np
import pandas as pd

from notebooks.workflow import evaluate_partition, seasonal_naive


class IdentityScaler:
    def transform(self, value):
        return np.asarray(value)
    def inverse_transform(self, value):
        return np.asarray(value)


class LastObservation:
    def predict(self, value, verbose=0):
        return np.array([[value.reshape(-1)[-1]]])


def test_seasonal_naive_repeats_only_the_last_observed_week():
    history = np.arange(1, 31)
    predicted = seasonal_naive(history, 15)
    np.testing.assert_array_equal(predicted, [24, 25, 26, 27, 28, 29, 30, 24, 25, 26, 27, 28, 29, 30, 24])


def test_recursive_evaluation_does_not_feed_future_actuals_into_an_origin():
    series = pd.Series(np.arange(75, dtype=float), index=pd.date_range("2018-01-01", periods=75))
    metrics, rows = evaluate_partition(series, 30, 75, {"ann": LastObservation()}, IdentityScaler(), "test")
    first = [row for row in rows if row["model"] == "ann" and row["horizon"] == 30 and row["origin"] == "2018-01-30"]
    assert len(first) == 30
    assert all(row["predicted"] == 29 for row in first)
    assert first[-1]["actual"] == 59
    assert all(row["date"] <= "2018-03-16" for row in rows)
    for horizon in ("7", "14", "30"):
        assert metrics["ann"]["horizons"][horizon]["origins"] == metrics["seasonal_naive"]["horizons"][horizon]["origins"]
