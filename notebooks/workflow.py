"""Notebook helpers. Serving preprocessing is imported rather than duplicated."""
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import pickle
import shutil

import numpy as np
import pandas as pd

from backend.app.config import Settings
from backend.app.schemas import ArtifactManifest, ForecastFilters, Postprocessing
from backend.app.services.dataset import parse_csv
from backend.app.services.preprocessing import aggregate_daily, recursive_forecast

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
TRAINING = PROCESSED / "training"
BUNDLE = ROOT / "backend" / "artifacts" / "order_count_daily" / "v1"
START = "2017-02-01"
END = "2018-07-31"
LOOKBACK = 30
HORIZONS = (7, 14, 30)
SEED = 42


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    temporary.replace(path)


def read_json(path):
    return json.loads(path.read_text())


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def prepare_olist():
    """Join item-level delivered sales without using payment/review joins."""
    required = ["olist_orders_dataset.csv", "olist_order_items_dataset.csv", "olist_products_dataset.csv", "olist_customers_dataset.csv", "product_category_name_translation.csv"]
    missing = [name for name in required if not (RAW / name).is_file()]
    if missing:
        raise FileNotFoundError("Missing Olist source files: " + ", ".join(missing))
    PROCESSED.mkdir(parents=True, exist_ok=True)
    sources = {}
    for path in sorted(RAW.glob("*.csv")):
        # Audit schema/row counts, never publish customer/review rows in outputs.
        frame = pd.read_csv(path)
        sources[path.name] = {"rows": len(frame), "columns": list(frame.columns), "sha256": sha256(path)}
    orders = pd.read_csv(RAW / required[0], usecols=["order_id", "customer_id", "order_status", "order_purchase_timestamp"])
    items = pd.read_csv(RAW / required[1], usecols=["order_id", "order_item_id", "product_id", "price"])
    products = pd.read_csv(RAW / required[2], usecols=["product_id", "product_category_name"])
    customers = pd.read_csv(RAW / required[3], usecols=["customer_id", "customer_state"])
    translation = pd.read_csv(RAW / required[4])
    for frame, keys in [(orders, ["order_id"]), (items, ["order_id", "order_item_id"]), (products, ["product_id"]), (customers, ["customer_id"]), (translation, ["product_category_name"])]:
        if frame.duplicated(keys).any():
            raise ValueError("Duplicate source keys: " + ", ".join(keys))
    if not items.order_id.isin(orders.order_id).all():
        raise ValueError("Some items reference unknown orders")
    orders["date"] = pd.to_datetime(orders.order_purchase_timestamp, errors="raise").dt.normalize()
    eligible = orders.loc[orders.order_status.eq("delivered") & orders.date.between(START, END)].copy()
    joined = items.merge(eligible[["order_id", "customer_id", "date"]], on="order_id", how="inner", validate="many_to_one")
    expected_rows = int(items.order_id.isin(eligible.order_id).sum())
    expected_revenue = float(items.loc[items.order_id.isin(eligible.order_id), "price"].sum())
    joined = joined.merge(products, on="product_id", how="left", validate="many_to_one", indicator=True)
    if not joined["_merge"].eq("both").all():
        raise ValueError("Some included items have no product record")
    joined = joined.drop(columns="_merge").merge(translation, on="product_category_name", how="left", validate="many_to_one")
    joined = joined.merge(customers, on="customer_id", how="left", validate="many_to_one", indicator=True)
    if not joined["_merge"].eq("both").all():
        raise ValueError("Some included orders have no customer region")
    normalized = pd.DataFrame({
        "order_id": joined.order_id, "date": joined.date.dt.strftime("%Y-%m-%d"),
        "order_item_id": joined.order_item_id.astype(int), "quantity": 1,
        "revenue": joined.price, "currency": "BRL", "product_id": joined.product_id,
        "category": joined.product_category_name_english.fillna(joined.product_category_name).fillna("Unknown"),
        "region": joined.customer_state.fillna("Unknown"),
    }).sort_values(["date", "order_id", "order_item_id"], kind="stable").reset_index(drop=True)
    assert len(normalized) == expected_rows
    assert normalized.order_id.nunique() == eligible.order_id.nunique()
    assert np.isclose(normalized.revenue.sum(), expected_revenue, atol=1e-6)
    assert not normalized.duplicated(["order_id", "order_item_id"]).any()
    output = PROCESSED / "olist_normalized.csv"
    normalized.to_csv(output, index=False, float_format="%.2f")
    data = parse_csv(output.read_bytes(), output.name, Settings())
    series = aggregate_daily(data, ForecastFilters(), "order_count", LOOKBACK)
    series.rename("order_count").rename_axis("date").to_csv(PROCESSED / "daily_order_count.csv")
    sample = ROOT / "data" / "sample" / "olist_schema_example.csv"
    sample.parent.mkdir(parents=True, exist_ok=True)
    normalized.head(5).to_csv(sample, index=False, float_format="%.2f")
    report = {
        "schema_version": "1", "source_files": sources,
        "source_order_statuses": {str(key): int(value) for key, value in orders.order_status.value_counts().items()},
        "included_status": "delivered", "date_convention": "purchase_date_wall_clock", "currency": "BRL",
        "complete_date_bounds": {"start": START, "end": END},
        "window_rationale": "Exclude sparse 2016/January launch records and the incomplete August 2018 tail. Use complete February 2017–July 2018 calendar months, fixed before model selection.",
        "coverage_assumption": "Each source purchase date within this window is present. No missing days were filled with zero; completeness is an Olist source/preparation assumption, not independently verifiable from transactions.",
        "rows": len(normalized), "unique_orders": int(normalized.order_id.nunique()),
        "quantity": int(normalized.quantity.sum()), "item_revenue_brl": round(float(normalized.revenue.sum()), 2),
        "days": len(series), "missing_calendar_days": int(len(pd.date_range(START, END).difference(pd.to_datetime(normalized.date.unique())))),
        "normalized_csv": {"path": "data/processed/olist_normalized.csv", "bytes": output.stat().st_size, "sha256": sha256(output)},
        "removed_attributes": ["customer identifiers", "city", "ZIP code", "geolocation", "reviews", "payment records", "seller identifiers"],
        "limitations": ["Delivered-order purchase-date counts are a fulfilled-sales proxy, not all placed demand.", "No current/live sales data is included.", "Source completeness and end-of-extract censoring cannot be proven from item rows alone."],
    }
    write_json(PROCESSED / "preparation.json", report)
    return report


def load_prepared_series():
    path = PROCESSED / "olist_normalized.csv"
    data = parse_csv(path.read_bytes(), path.name, Settings())
    return aggregate_daily(data, ForecastFilters(), "order_count", LOOKBACK)


def configure_tensorflow():
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
    os.environ.setdefault("TF_DETERMINISTIC_OPS", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "2")
    import tensorflow as tf
    try:
        tf.config.threading.set_inter_op_parallelism_threads(2)
        tf.config.threading.set_intra_op_parallelism_threads(2)
    except RuntimeError:
        pass  # An existing notebook kernel may already have initialized TensorFlow.
    tf.keras.utils.set_random_seed(SEED)
    tf.config.experimental.enable_op_determinism()
    return tf


def build_model(name, tf):
    tf.keras.utils.set_random_seed(SEED)
    inputs = tf.keras.Input(shape=(LOOKBACK,) if name == "ann" else (LOOKBACK, 1))
    if name == "ann":
        layer = tf.keras.layers.Dense(64, activation="relu")(inputs)
        layer = tf.keras.layers.Dense(32, activation="relu")(layer)
    else:
        layer = (tf.keras.layers.LSTM if name == "lstm" else tf.keras.layers.GRU)(32)(inputs)
        layer = tf.keras.layers.Dense(16, activation="relu")(layer)
    outputs = tf.keras.layers.Dense(1)(layer)
    model = tf.keras.Model(inputs, outputs, name=name)
    model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate=0.001, clipnorm=1.0), loss="mse")
    return model


def train_models(max_epochs=60):
    tf = configure_tensorflow()
    from sklearn.preprocessing import MinMaxScaler
    series = load_prepared_series()
    count = len(series)
    train_end = int(count * 0.7)
    validation_end = train_end + int(count * 0.15)
    scaler = MinMaxScaler().fit(series.iloc[:train_end].to_numpy().reshape(-1, 1))
    scaled = scaler.transform(series.to_numpy().reshape(-1, 1)).reshape(-1)
    origins = np.arange(LOOKBACK, validation_end)
    inputs = np.array([scaled[index - LOOKBACK:index] for index in origins], dtype=np.float32)
    targets = scaled[origins].astype(np.float32)
    train_mask = origins < train_end
    split = {
        "train_end_index": train_end, "validation_end_index": validation_end, "total_days": count,
        "train": {"start": str(series.index[0].date()), "end": str(series.index[train_end - 1].date()), "days": train_end},
        "validation": {"start": str(series.index[train_end].date()), "end": str(series.index[validation_end - 1].date()), "days": validation_end - train_end},
        "test": {"start": str(series.index[validation_end].date()), "end": str(series.index[-1].date()), "days": count - validation_end},
    }
    TRAINING.mkdir(parents=True, exist_ok=True)
    with (TRAINING / "scaler.pkl").open("wb") as stream:
        pickle.dump(scaler, stream)
    histories = {}
    for name in ("ann", "lstm", "gru"):
        print("Training", name.upper(), "with", int(train_mask.sum()), "training windows", flush=True)
        model = build_model(name, tf)
        x = inputs if name == "ann" else inputs[..., None]
        options = tf.data.Options()
        options.threading.private_threadpool_size = 1
        options.threading.max_intra_op_parallelism = 1
        def dataset(mask):
            return tf.data.Dataset.from_tensor_slices((x[mask], targets[mask])).batch(32).with_options(options)
        history = model.fit(dataset(train_mask), validation_data=dataset(~train_mask), epochs=max_epochs,
                            callbacks=[tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=10, min_delta=1e-6, restore_best_weights=True)], verbose=0)
        model.save(TRAINING / (name + ".keras"))
        histories[name] = {"loss": [float(value) for value in history.history["loss"]], "val_loss": [float(value) for value in history.history["val_loss"]],
                           "epochs": len(history.history["loss"]), "best_epoch": int(np.argmin(history.history["val_loss"]) + 1), "parameters": model.count_params()}
        print(name.upper(), "saved; best epoch:", histories[name]["best_epoch"], flush=True)
    write_json(TRAINING / "splits.json", split)
    write_json(TRAINING / "fit_history.json", histories)
    write_json(TRAINING / "training_config.json", {
        "seed": SEED, "lookback": LOOKBACK, "max_epochs": max_epochs, "batch_size": 32, "optimizer": "Adam", "learning_rate": 0.001,
        "loss": "mse", "shuffle": False, "early_stopping_patience": 10, "early_stopping_min_delta": 1e-6,
        "scaler_fit_partition": "train_only", "test_used_during_fit": False, "architecture": "ANN 64/32 ReLU; LSTM/GRU 32 units + Dense 16 ReLU; linear output",
        "lookback_selection": "One predeclared 30-day candidate; no claim of an exhaustive hyperparameter search.",
        "deterministic_ops": True, "postprocessing": {"clip_min": 0, "round_decimals": None},
        "library_versions": {name: version(name) for name in ("tensorflow", "keras", "numpy", "pandas", "scikit-learn")},
    })
    return split, histories


class CompiledPredictor:
    """Speed up many one-step calls without creating a new tf.data pipeline."""
    def __init__(self, model, tf):
        self.model = model
        self.input_shape = model.input_shape
        self.call = tf.function(lambda value: model([value] if isinstance(model.input, (list, tuple)) else value, training=False), input_signature=[tf.TensorSpec(model.input_shape, tf.float32)])
    def predict(self, value, verbose=0):
        return self.call(np.asarray(value, dtype=np.float32)).numpy()


def seasonal_naive(history, horizon):
    week = np.asarray(history[-7:], dtype=float)
    return np.resize(week, horizon)


def score(actual, predicted):
    error = np.asarray(predicted) - np.asarray(actual)
    return {"mae": float(np.mean(np.abs(error))), "rmse": float(np.sqrt(np.mean(np.square(error))))}


def evaluate_partition(series, start, end, models, scaler, partition):
    results, rows = {}, []
    for name, model in [("seasonal_naive", None), *models.items()]:
        horizons = {}
        print("Evaluating", partition, name, flush=True)
        for horizon in HORIZONS:
            origins = list(range(start, end - horizon + 1, 7))
            actual_all, predicted_all = [], []
            for origin in origins:
                history = series.iloc[:origin].to_numpy()
                predicted = seasonal_naive(history, horizon) if model is None else recursive_forecast(history, model, scaler, LOOKBACK, horizon, name, Postprocessing())
                actual = series.iloc[origin:origin + horizon].to_numpy()
                actual_all.extend(actual)
                predicted_all.extend(predicted)
                for step, (real, prediction) in enumerate(zip(actual, predicted), 1):
                    rows.append({"partition": partition, "model": name, "horizon": horizon, "origin": str(series.index[origin - 1].date()),
                                 "date": str(series.index[origin + step - 1].date()), "step": step, "actual": float(real), "predicted": float(prediction)})
            horizons[str(horizon)] = {**score(actual_all, predicted_all), "origins": len(origins),
                                      "first_forecast_date": str(series.index[origins[0]].date()), "last_forecast_date": str(series.index[origins[-1]].date())}
        results[name] = {"mae": float(np.mean([value["mae"] for value in horizons.values()])),
                         "rmse": float(np.mean([value["rmse"] for value in horizons.values()])), "horizons": horizons}
    return results, rows


def evaluate_and_export():
    tf = configure_tensorflow()
    series = load_prepared_series()
    split = read_json(TRAINING / "splits.json")
    configuration = read_json(TRAINING / "training_config.json")
    with (TRAINING / "scaler.pkl").open("rb") as stream:
        scaler = pickle.load(stream)
    models = {name: CompiledPredictor(tf.keras.models.load_model(TRAINING / (name + ".keras"), compile=False, safe_mode=True), tf) for name in ("ann", "lstm", "gru")}
    validation, validation_rows = evaluate_partition(series, split["train_end_index"], split["validation_end_index"], models, scaler, "validation")
    best = min(models, key=lambda name: (validation[name]["mae"], validation[name]["rmse"]))
    # Persist the selection before looking at test scores.
    write_json(TRAINING / "selection.json", {"best_model": best, "criterion": "mean validation MAE across 7/14/30 days; tie-break mean RMSE", "test_used_for_selection": False})
    print("Validation-selected model:", best.upper(), flush=True)
    test, test_rows = evaluate_partition(series, split["validation_end_index"], len(series), models, scaler, "test")
    baseline_better = {partition: scores[best]["mae"] >= scores["seasonal_naive"]["mae"] for partition, scores in (("validation", validation), ("test", test))}
    metrics = {"target": "order_count", "unit": "orders", "best_model": best,
               "criterion": "equal-weight mean of horizon MAEs on rolling validation origins; RMSE tie-break",
               "validation": validation, "test": test, "baseline_at_least_as_good_as_best_dl": baseline_better,
               "splits": split, "training": configuration, "fit_history": read_json(TRAINING / "fit_history.json"),
               "evaluation": {"origin_stride_days": 7, "horizons": list(HORIZONS), "overlapping_origins": True,
                              "aggregation": "Pool errors within each horizon, then average horizon metrics equally. Errors are correlated; no confidence intervals are claimed.",
                              "model_weights": "Train-partition weights restored by one-step validation early stopping; no refit on validation/test."},
               "normalized_csv_sha256": sha256(PROCESSED / "olist_normalized.csv"), "generated_at": datetime.now(timezone.utc).isoformat()}
    pd.DataFrame(validation_rows + test_rows).to_csv(PROCESSED / "evaluation_predictions.csv", index=False)
    BUNDLE.mkdir(parents=True, exist_ok=True)
    if (BUNDLE / "manifest.json").exists():
        (BUNDLE / "manifest.json").unlink()  # Do not expose a partially replaced bundle.
    for name in ("ann", "lstm", "gru"):
        shutil.copy2(TRAINING / (name + ".keras"), BUNDLE / (name + ".keras"))
    shutil.copy2(TRAINING / "scaler.pkl", BUNDLE / "scaler.pkl")
    write_json(BUNDLE / "metrics.json", metrics)
    shutil.copy2(PROCESSED / "preparation.json", BUNDLE / "preparation.json")
    manifest = {"version": "v1", "schema_version": "1", "target": "order_count", "interval": "daily", "unit": "orders", "currency": None,
                "lookback": LOOKBACK, "min_history": LOOKBACK, "horizons": list(HORIZONS), "feature_order": ["value"],
                "models": {name: {"file": name + ".keras", "input_shape": [None, LOOKBACK] if name == "ann" else [None, LOOKBACK, 1]} for name in models},
                "scaler": "scaler.pkl", "best_model": best, "scope": "global", "supported_filters": [], "training_date_bounds": {key: split["train"][key] for key in ("start", "end")},
                "preparation_policy": "olist_delivered_purchase_date", "date_convention": "purchase_date_wall_clock", "gap_policy": "zero_if_coverage_confirmed",
                "inference_strategy": "recursive", "postprocessing": {"clip_min": 0, "round_decimals": None}, "library_versions": configuration["library_versions"], "metrics_file": "metrics.json"}
    ArtifactManifest.model_validate(manifest)
    write_json(BUNDLE / "manifest.json", manifest)
    return metrics


def plot_training():
    import matplotlib.pyplot as plt
    histories = read_json(TRAINING / "fit_history.json")
    figure, axes = plt.subplots(1, 3, figsize=(12, 3.4))
    for axis, (name, values) in zip(axes, histories.items()):
        axis.plot(values["loss"], label="Train")
        axis.plot(values["val_loss"], label="Validation")
        axis.set(title=name.upper(), xlabel="Epoch (zero-based)", ylabel="Scaled MSE")
        axis.legend()
    figure.tight_layout()
    return figure


def plot_evaluation():
    import matplotlib.pyplot as plt
    metrics = read_json(BUNDLE / "metrics.json")
    predictions = pd.read_csv(PROCESSED / "evaluation_predictions.csv")
    chosen = predictions[(predictions.partition == "test") & (predictions.model == metrics["best_model"]) & (predictions.horizon == 30)]
    chosen = chosen[chosen.origin == chosen.origin.min()]
    figure, axes = plt.subplots(1, 2, figsize=(12, 3.8))
    names = ["seasonal_naive", "ann", "lstm", "gru"]
    axes[0].bar(names, [metrics["test"][name]["mae"] for name in names], color=["#737373", "#2563eb", "#2563eb", "#2563eb"])
    axes[0].set(title="Test MAE (mean across horizons)", ylabel="Orders")
    axes[0].tick_params(axis="x", rotation=15)
    axes[1].plot(pd.to_datetime(chosen.date), chosen.actual, label="Actual", color="#404040")
    axes[1].plot(pd.to_datetime(chosen.date), chosen.predicted, label=metrics["best_model"].upper(), linestyle="--", color="#2563eb")
    axes[1].set(title="First 30-day test origin", ylabel="Orders")
    axes[1].legend()
    axes[1].tick_params(axis="x", rotation=25)
    figure.tight_layout()
    return figure


def verify_exports():
    """Compare exported runtime results to stored notebook test-origin predictions."""
    from fastapi.testclient import TestClient
    from backend.app.main import create_app
    from backend.app.services.inference import ModelRegistry
    registry = ModelRegistry.discover(ROOT / "backend" / "artifacts")
    if not registry.ready or set(registry.bundles["order_count"].models) != {"ann", "lstm", "gru"}:
        raise AssertionError("All three exported models must load through the real registry")
    predictions = pd.read_csv(PROCESSED / "evaluation_predictions.csv")
    split = read_json(TRAINING / "splits.json")
    results = []
    path = PROCESSED / "olist_normalized.csv"
    with TestClient(create_app(registry=registry)) as client:
        assert client.get("/health").json()["models_ready"]
        response = client.post("/datasets", files={"file": (path.name, path.read_bytes(), "text/csv")})
        assert response.status_code == 201, response.text
        dataset_id = response.json()["dataset_id"]
        for model in ("ann", "lstm", "gru"):
            for horizon in HORIZONS:
                subset = predictions[(predictions.partition == "test") & (predictions.model == model) & (predictions.horizon == horizon)]
                expected = subset[subset.origin == subset.origin.min()]
                response = client.post("/forecasts", json={"dataset_id": dataset_id, "model": model, "horizon_steps": horizon,
                    "filters": {"end_date": split["validation"]["end"]}})
                assert response.status_code == 201, response.text
                actual = response.json()
                np.testing.assert_allclose([point["value"] for point in actual["forecast"]], expected.predicted.to_numpy(), rtol=1e-5, atol=1e-4)
                assert [point["date"] for point in actual["forecast"]] == expected.date.tolist()
                exported = client.get("/forecasts/" + actual["forecast_id"] + "/export")
                assert exported.status_code == 200
                import io
                csv_values = pd.read_csv(io.StringIO(exported.text)).predicted_value.to_numpy()
                np.testing.assert_allclose(csv_values, [point["value"] for point in actual["forecast"]], rtol=0, atol=1e-10)
                results.append({"model": model, "horizon": horizon, "max_absolute_difference": float(np.max(np.abs(expected.predicted.to_numpy() - np.array([point["value"] for point in actual["forecast"]])))), "csv_matches": True})
        best = client.post("/forecasts", json={"dataset_id": dataset_id, "model": "best", "horizon_steps": 7}).json()
        assert best["resolved_model"] == read_json(BUNDLE / "manifest.json")["best_model"]
    report = {"models_ready": True, "checked_requests": results, "best_model_resolution": True, "rtol": 1e-5, "atol": 1e-4}
    write_json(BUNDLE / "parity.json", report)
    return report
