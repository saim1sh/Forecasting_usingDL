import json
import pickle
from dataclasses import replace

import numpy as np
import pytest

from backend.app.errors import APIError
from backend.app.schemas import ForecastFilters, Postprocessing
from backend.app.services.dataset import parse_csv
from backend.app.services.inference import ModelRegistry, artifact_path
from backend.app.services.preprocessing import aggregate_daily, recursive_forecast
from backend.app.services.store import MemoryStore
from backend.tests.conftest import AffineScaler, Clock, StepModel, manifest_dict


def test_item_revenue_quantity_and_unique_order_aggregation(settings, csv_bytes):
    data = parse_csv(csv_bytes, "orders.csv", settings)
    assert aggregate_daily(data, ForecastFilters(), "order_count", 30).iloc[0] == 2
    assert aggregate_daily(data, ForecastFilters(), "quantity", 30).iloc[0] == 3
    assert aggregate_daily(data, ForecastFilters(), "revenue", 30).iloc[0] == 30
    assert aggregate_daily(data, ForecastFilters(category="Home"), "order_count", 30).iloc[0] == 1


def test_missing_calendar_days_require_explicit_coverage(settings):
    content = b'date,order_id,order_item_id\n2018-01-01,a,1\n2018-01-03,b,1'
    data = parse_csv(content, "orders.csv", settings)
    with pytest.raises(APIError, match="Confirm complete source coverage"):
        aggregate_daily(data, ForecastFilters(), "order_count", 1)
    data.coverage_confirmed = True
    assert aggregate_daily(data, ForecastFilters(), "order_count", 1).tolist() == [1, 0, 1]


def test_timestamp_boundary_days_are_excluded_without_claiming_completeness(settings):
    data = parse_csv(b'date,order_id,order_item_id\n2018-01-01 12:00:00,a,1\n2018-01-02 12:00:00,b,1\n2018-01-03 12:00:00,c,1', "orders.csv", settings)
    assert data.date_bounds == {"start": "2018-01-02", "end": "2018-01-02"}
    assert data.observed_date_bounds["end"] == "2018-01-03"


def test_recursive_feedback_uses_scaled_postprocessed_values():
    class NegativeModel(StepModel):
        def predict(self, value, verbose=0):
            self.shapes.append(value.copy())
            return np.array([[-100.0]])
    model = NegativeModel()
    values = recursive_forecast([2, 2, 2], model, AffineScaler(), 3, 2, "ann", Postprocessing())
    assert values == [0, 0]
    assert model.shapes[1].reshape(-1)[-1] == -5  # Scaled clipped zero, not raw -100.


def test_model_registry_loads_only_valid_trusted_artifacts(tmp_path):
    folder = tmp_path / "order_count_daily" / "v1"
    folder.mkdir(parents=True)
    (folder / "manifest.json").write_text(json.dumps(manifest_dict()))
    for name in ("ann", "gru"):
        (folder / (name + ".keras")).write_text("test loader fixture")
    (folder / "scaler.pkl").write_bytes(pickle.dumps(AffineScaler()))
    registry = ModelRegistry.discover(tmp_path, model_loader=lambda path: StepModel(path.stem))
    assert registry.ready and set(registry.bundles["order_count"].models) == {"ann", "gru"}
    with pytest.raises(ValueError, match="inside the trusted"):
        artifact_path(folder, "../../outside.pkl", ".pkl")
    manifest = manifest_dict()
    manifest["feature_order"] = ["unknown"]
    (folder / "manifest.json").write_text(json.dumps(manifest))
    assert not ModelRegistry.discover(tmp_path).ready
    manifest = manifest_dict()
    manifest["library_versions"] = {"numpy": "0.0.0"}
    (folder / "manifest.json").write_text(json.dumps(manifest))
    assert not ModelRegistry.discover(tmp_path, model_loader=lambda path: StepModel(path.stem)).ready


def test_memory_dataset_limits_and_expiry_release_capacity(settings, csv_bytes):
    clock = Clock()
    store = MemoryStore(replace(settings, max_datasets=1), clock)
    data = parse_csv(csv_bytes, "orders.csv", settings)
    entry = store.add_dataset(data)
    with pytest.raises(APIError, match="dataset limit"):
        store.add_dataset(data)
    clock.advance(settings.ttl_seconds)
    assert store.add_dataset(data).id != entry.id
    tiny = MemoryStore(replace(settings, cache_bytes=1))
    with pytest.raises(APIError, match="cache is full"):
        tiny.add_dataset(data)


def test_changed_dataset_cannot_accept_an_inflight_forecast(settings, csv_bytes):
    store = MemoryStore(settings)
    data = parse_csv(csv_bytes, "orders.csv", settings)
    entry = store.add_dataset(data)
    store.replace_dataset(entry.id, data)
    with pytest.raises(APIError, match="mapping changed"):
        store.add_forecast(entry, {})


def test_expired_parent_cannot_receive_a_completed_forecast(settings, csv_bytes):
    clock = Clock()
    store = MemoryStore(settings, clock)
    entry = store.add_dataset(parse_csv(csv_bytes, "orders.csv", settings))
    clock.advance(settings.ttl_seconds)
    with pytest.raises(APIError) as error:
        store.add_forecast(entry, {})
    assert error.value.status == 410
    assert not store.forecasts


def test_forecast_cache_budget_is_enforced(settings, csv_bytes):
    data = parse_csv(csv_bytes, "orders.csv", settings)
    store = MemoryStore(replace(settings, cache_bytes=data.memory_bytes + 8))
    entry = store.add_dataset(data)
    with pytest.raises(APIError, match="cache space"):
        store.add_forecast(entry, {"history": [], "forecast": []})
    assert not store.forecasts
