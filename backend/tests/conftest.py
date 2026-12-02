from datetime import datetime, timedelta, timezone
import csv
import io

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app
from backend.app.schemas import ArtifactManifest
from backend.app.services.inference import Bundle, ModelRegistry
from backend.app.services.store import MemoryStore


class AffineScaler:
    n_features_in_ = 1
    def transform(self, value):
        return (np.asarray(value, dtype=float) - 10) / 2
    def inverse_transform(self, value):
        return np.asarray(value, dtype=float) * 2 + 10


class StepModel:
    def __init__(self, architecture="ann"):
        self.input_shape = (None, 3) if architecture == "ann" else (None, 3, 1)
        self.shapes = []
    def predict(self, value, verbose=0):
        self.shapes.append(value.shape)
        return np.array([[value.reshape(-1)[-1] + 1]])


def manifest_dict():
    return {
        "version": "test-v1", "schema_version": "1", "target": "order_count", "interval": "daily", "unit": "orders",
        "lookback": 3, "min_history": 30, "horizons": [7, 14, 30], "feature_order": ["value"],
        "models": {"ann": {"file": "ann.keras", "input_shape": [None, 3]}, "gru": {"file": "gru.keras", "input_shape": [None, 3, 1]}},
        "scaler": "scaler.pkl", "best_model": "gru", "scope": "global", "supported_filters": [],
        "training_date_bounds": {"start": "2017-01-01", "end": "2017-12-31"},
        "preparation_policy": "olist_delivered_purchase_date", "date_convention": "purchase_date_wall_clock",
        "gap_policy": "zero_if_coverage_confirmed", "inference_strategy": "recursive", "library_versions": {"fixture": "test-only"},
    }


@pytest.fixture
def registry():
    manifest = ArtifactManifest.model_validate(manifest_dict())
    return ModelRegistry({"order_count": Bundle(manifest, {"ann": StepModel(), "gru": StepModel("gru")}, {"ann": AffineScaler(), "gru": AffineScaler()}, {"gru": {"mae": 1.5, "rmse": 2.0}})})


@pytest.fixture
def csv_bytes():
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(["date", "order_id", "order_item_id", "quantity", "revenue", "currency", "category", "region"])
    for day in range(60):
        date = (datetime(2018, 1, 1) + timedelta(days=day)).date().isoformat()
        for order, item, category in [("a", "1", "Home"), ("a", "2", "Home"), ("b", "1", "Sport")]:
            writer.writerow([date, str(day) + order, item, 1, 10, "BRL", category, "SP"])
    return stream.getvalue().encode()


@pytest.fixture
def settings(tmp_path):
    return Settings(artifact_dir=tmp_path, cleanup_seconds=0.01)


@pytest.fixture
def client(settings, registry):
    with TestClient(create_app(settings=settings, registry=registry)) as session:
        yield session


def upload(client, content, **fields):
    return client.post("/datasets", files={"file": ("orders.csv", content, "text/csv")}, data=fields)


def forecast_body(dataset_id, **changes):
    return {"dataset_id": dataset_id, "target": "order_count", "interval": "daily", "horizon_steps": 7, "model": "best", **changes}


class Clock:
    def __init__(self):
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    def __call__(self):
        return self.now
    def advance(self, seconds):
        self.now += timedelta(seconds=seconds)
