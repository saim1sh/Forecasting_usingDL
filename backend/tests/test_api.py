import csv
import io
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.services.inference import ModelRegistry
from backend.app.services.store import MemoryStore
from backend.tests.conftest import Clock, forecast_body, upload


def test_upload_metadata_capabilities_and_cors(client, csv_bytes):
    response = upload(client, csv_bytes)
    assert response.status_code == 201
    data = response.json()
    assert data["row_count"] == 180 and len(data["preview"]) == 5
    assert data["mapping"]["date"] == "date" and not data["requires_mapping"]
    assert data["date_bounds"] == {"start": "2018-01-01", "end": "2018-03-01"}
    options = client.get(f'/datasets/{data["dataset_id"]}/options?field=category&q=ho&limit=1').json()
    assert options["values"] == ["Home"]
    assert options["filters"]["category"] == {"available": True, "supported": False, "reason": "Only global-scope trained models are supported."}
    assert options["models"][0]["value"] == "best"
    assert options["column_availability"]["revenue"]
    assert client.get("/health", headers={"Origin": "http://localhost:3000"}).headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-origin" not in client.get("/health", headers={"Origin": "https://unknown.example"}).headers


def test_real_pipeline_resolves_best_counts_orders_and_exports_same_values(client, csv_bytes, registry):
    dataset_id = upload(client, csv_bytes).json()["dataset_id"]
    response = client.post("/forecasts", json=forecast_body(dataset_id))
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["resolved_model"] == "gru" and data["requested_model"] == "best"
    assert data["history"][-1]["value"] == 2  # Three item rows but only two orders.
    assert data["forecast_start"] == "2018-03-02" and data["forecast_end"] == "2018-03-08"
    assert [point["value"] for point in data["forecast"]] == [4, 6, 8, 10, 12, 14, 16]
    assert data["validation_metrics"]["mae"] == 1.5
    assert registry.bundles["order_count"].models["gru"].shapes == [(1, 3, 1)] * 7
    exported = client.get(f'/forecasts/{data["forecast_id"]}/export')
    assert exported.status_code == 200 and "attachment" in exported.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(exported.text)))
    assert [float(row["predicted_value"]) for row in rows] == [point["value"] for point in data["forecast"]]


def test_historical_selection_and_ann_shape(client, csv_bytes, registry):
    dataset_id = upload(client, csv_bytes).json()["dataset_id"]
    data = client.post("/forecasts", json=forecast_body(dataset_id, model="ann", horizon_steps=14, filters={"start_date": "2018-01-01", "end_date": "2018-02-01"})).json()
    assert data["forecast_start"] == "2018-02-02" and len(data["forecast"]) == 14
    assert data["configuration"]["end_date"] == "2018-02-01"
    assert registry.bundles["order_count"].models["ann"].shapes == [(1, 3)] * 14


def test_missing_models_do_not_block_upload_or_fabricate_predictions(settings, csv_bytes):
    with TestClient(create_app(settings=settings, registry=ModelRegistry())) as client:
        assert client.get("/health").json()["models_ready"] is False
        dataset_id = upload(client, csv_bytes).json()["dataset_id"]
        assert client.get(f'/datasets/{dataset_id}/options').json()["models"] == []
        response = client.post("/forecasts", json=forecast_body(dataset_id))
        assert response.status_code == 503 and response.json()["error"]["code"] == "MODEL_UNAVAILABLE"
        assert "forecast" not in response.json()


@pytest.mark.parametrize("changes,code", [
    ({"interval": "weekly"}, "UNSUPPORTED_INTERVAL"),
    ({"horizon_steps": 8}, "UNSUPPORTED_HORIZON"),
    ({"filters": {"category": "Home"}}, "UNSUPPORTED_FILTER"),
    ({"filters": {"start_date": "2018-01-01", "end_date": "2018-01-10"}}, "INSUFFICIENT_HISTORY"),
    ({"filters": {"end_date": "2020-01-01"}}, "INVALID_DATE_RANGE"),
])
def test_unsupported_settings_are_actionable_errors(client, csv_bytes, changes, code):
    dataset_id = upload(client, csv_bytes).json()["dataset_id"]
    response = client.post("/forecasts", json=forecast_body(dataset_id, **changes))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == code


def test_mapping_can_resolve_unrecognized_columns_and_explicit_date_format(client):
    pending = upload(client, b'purchased,order,item\n01/02/2018,a,1\n02/02/2018,b,1').json()
    assert pending["requires_mapping"] and pending["date_bounds"] is None
    mapping = {"date": "purchased", "order_id": "order", "order_item_id": "item"}
    url = f'/datasets/{pending["dataset_id"]}/mapping'
    assert client.patch(url, json={"mapping": mapping}).status_code == 422
    mapped = client.patch(url, json={"mapping": mapping, "date_format": "%d/%m/%Y"}).json()
    assert not mapped["requires_mapping"] and mapped["date_bounds"]["start"] == "2018-02-01"
    assert client.patch(url, json={"mapping": {"date": "nonexistent"}}).status_code == 422
    assert not client.get(f'/datasets/{pending["dataset_id"]}/options').json()["requires_mapping"]


@pytest.mark.parametrize("content,code", [
    (b'', "INVALID_CSV"), (b'date,date\na,b', "INVALID_HEADERS"),
    (b'date,order_id,order_item_id\n2018-01-01,a', "INVALID_CSV"),
    (b'date,order_id,order_item_id\n2018-02-30,a,1', "INVALID_DATE"),
    (b'date,order_id,order_item_id\n1000-01-01,a,1', "INVALID_DATE"),
    (b'date,order_id,order_item_id\n2018-01-01,a,1\n2018-01-01,a,1', "DUPLICATE_ITEM"),
    (b'date,order_id,order_item_id,revenue\n2018-01-01,a,1,-10', "INVALID_NUMBER"),
    (b'date,order_id,order_item_id,currency\n2018-01-01,a,1,BRL\n2018-01-02,b,1,USD', "INVALID_CURRENCY"),
    (b'\xff\xfe', "INVALID_ENCODING"),
])
def test_invalid_csvs_are_rejected_without_cache_entries(client, content, code):
    response = upload(client, content)
    assert response.status_code == 422 and response.json()["error"]["code"] == code
    assert not client.app.state.store.datasets


def test_file_and_streaming_body_limits(settings):
    tiny = replace(settings, max_upload_bytes=64)
    with TestClient(create_app(settings=tiny, registry=ModelRegistry())) as client:
        assert upload(client, b'x' * 65).status_code == 413
        response = upload(client, b'x' * (70 * 1024))
        assert response.status_code == 413 and response.json()["error"]["code"] == "FILE_TOO_LARGE"


def test_validation_errors_use_the_documented_envelope(client):
    response = client.post("/forecasts", json={"dataset_id": "x", "horizon_steps": "7"})
    assert response.status_code == 422 and response.json()["error"]["code"] == "INVALID_REQUEST"
    assert client.get("/datasets/unknown/options").status_code == 404
    assert client.get("/datasets/unknown/options?limit=101").status_code == 422
    assert client.post("/datasets").json()["error"]["code"] == "INVALID_REQUEST"


def test_expired_datasets_and_forecasts_are_gone(settings, registry, csv_bytes):
    clock = Clock()
    store = MemoryStore(settings, clock)
    with TestClient(create_app(settings=settings, registry=registry, store=store)) as client:
        dataset_id = upload(client, csv_bytes).json()["dataset_id"]
        forecast = client.post("/forecasts", json=forecast_body(dataset_id)).json()
        assert forecast["expires_at"] == store.get_dataset(dataset_id).expires_at.isoformat()
        clock.advance(3600)
        assert client.get(f'/datasets/{dataset_id}/options').status_code == 410
        assert client.get(f'/forecasts/{forecast["forecast_id"]}/export').status_code == 410


def test_remapping_invalidates_backend_forecast_exports(client, csv_bytes):
    dataset_id = upload(client, csv_bytes).json()["dataset_id"]
    forecast = client.post("/forecasts", json=forecast_body(dataset_id)).json()
    assert client.patch(f'/datasets/{dataset_id}/mapping', json={"mapping": {"date": "date"}}).status_code == 200
    assert client.get(f'/forecasts/{forecast["forecast_id"]}/export').status_code == 410


def test_csv_export_escapes_text_but_preserves_numeric_values(client, csv_bytes, registry):
    registry.bundles["order_count"].manifest.version = "=FORMULA()"
    dataset_id = upload(client, csv_bytes).json()["dataset_id"]
    forecast = client.post("/forecasts", json=forecast_body(dataset_id)).json()
    rows = list(csv.DictReader(io.StringIO(client.get(f'/forecasts/{forecast["forecast_id"]}/export').text)))
    assert rows[0]["artifact_version"] == "'=FORMULA()"
    assert rows[0]["predicted_value"] == "4.0"


def test_periodic_cleanup_runs_without_followup_requests(settings, registry, csv_bytes):
    import time
    clock = Clock()
    store = MemoryStore(settings, clock)
    with TestClient(create_app(settings=settings, registry=registry, store=store)) as client:
        dataset_id = upload(client, csv_bytes).json()["dataset_id"]
        clock.advance(settings.ttl_seconds)
        deadline = time.monotonic() + 1
        while dataset_id in store.datasets and time.monotonic() < deadline:
            time.sleep(0.01)
        assert dataset_id not in store.datasets


def test_nonfinite_model_outputs_are_not_returned_as_success(client, csv_bytes, registry):
    import numpy as np
    model = registry.bundles["order_count"].models["gru"]
    model.predict = lambda inputs, verbose=0: np.array([[np.nan]])
    dataset_id = upload(client, csv_bytes).json()["dataset_id"]
    response = client.post("/forecasts", json=forecast_body(dataset_id))
    assert response.status_code == 503 and response.json()["error"]["code"] == "INFERENCE_FAILED"
    assert not client.app.state.store.forecasts


def test_coverage_confirmation_can_be_updated_through_the_api(client, csv_bytes):
    lines = csv_bytes.decode().splitlines()
    sparse = '\n'.join(line for line in lines if not line.startswith('2018-01-15,')).encode()
    dataset_id = upload(client, sparse).json()["dataset_id"]
    blocked = client.post("/forecasts", json=forecast_body(dataset_id))
    assert blocked.status_code == 422 and blocked.json()["error"]["code"] == "COVERAGE_CONFIRMATION_REQUIRED"
    changed = client.patch(f'/datasets/{dataset_id}/mapping', json={"mapping": {}, "coverage_confirmed": True})
    assert changed.status_code == 200 and changed.json()["coverage_confirmed"]
    result = client.post("/forecasts", json=forecast_body(dataset_id))
    assert result.status_code == 201
    assert next(point["value"] for point in result.json()["history"] if point["date"] == "2018-01-15") == 0
