"""Discover trusted bundles at startup and run validated recursive inference."""
from dataclasses import dataclass, field
import json
from importlib.metadata import version as installed_version
import logging
from pathlib import Path
import pickle
from threading import Lock

import numpy as np
import pandas as pd

from ..errors import APIError
from ..schemas import ArtifactManifest
from .dataset import available_targets
from .preprocessing import aggregate_daily, recursive_forecast

logger = logging.getLogger(__name__)
TARGET_LABELS = {"order_count": "Daily Order Count", "quantity": "Daily Sales Quantity", "revenue": "Daily Revenue"}


@dataclass
class Bundle:
    manifest: ArtifactManifest
    models: dict
    scalers: dict
    metrics: dict = field(default_factory=dict)
    lock: Lock = field(default_factory=Lock)


def artifact_path(folder: Path, filename: str, suffix: str):
    path = (folder / filename).resolve()
    try:
        path.relative_to(folder.resolve())
    except ValueError:
        raise ValueError("Artifact filenames must remain inside the trusted bundle directory")
    if path.suffix != suffix or not path.is_file():
        raise ValueError("A required artifact is missing or has an invalid extension")
    return path


def load_keras(path):
    from tensorflow.keras.models import load_model
    return load_model(path, compile=False, safe_mode=True)


class ModelRegistry:
    def __init__(self, bundles=None):
        self.bundles = bundles or {}
        self.unavailable_bundles = 0

    @classmethod
    def discover(cls, root, model_loader=load_keras):
        registry = cls()
        duplicates = set()
        for manifest_path in sorted(Path(root).glob("**/manifest.json")):
            try:
                manifest = ArtifactManifest.model_validate_json(manifest_path.read_text())
                if manifest.target in registry.bundles or manifest.target in duplicates:
                    duplicates.add(manifest.target)
                    registry.bundles.pop(manifest.target, None)
                    raise ValueError("More than one active manifest declares the same target")
                folder = manifest_path.parent
                for package, expected_version in manifest.library_versions.items():
                    if package in {"tensorflow", "keras", "numpy", "pandas", "scikit-learn"} and installed_version(package) != expected_version:
                        raise ValueError("Installed library version differs from the training manifest: " + package)
                models, scalers = {}, {}
                for name, spec in manifest.models.items():
                    try:
                        model = model_loader(artifact_path(folder, spec.file, ".keras"))
                        with artifact_path(folder, spec.scaler or manifest.scaler, ".pkl").open("rb") as stream:
                            scaler = pickle.load(stream)  # Trusted project artifacts only, never uploads.
                        if tuple(model.input_shape) != tuple(spec.input_shape):
                            raise ValueError("Loaded model shape differs from the manifest")
                        if getattr(scaler, "n_features_in_", 1) != 1:
                            raise ValueError("The scaler must accept exactly one target feature")
                        probe = np.asarray(scaler.transform(np.zeros((manifest.lookback, 1))), dtype=float)
                        if probe.shape != (manifest.lookback, 1) or not np.isfinite(probe).all():
                            raise ValueError("The scaler transform is incompatible")
                        models[name], scalers[name] = model, scaler
                    except Exception:
                        logger.exception("Cannot load model %s from bundle %s", name, manifest_path)
                if not models:
                    raise ValueError("No models could be loaded")
                metrics = {}
                metrics_path = folder / manifest.metrics_file
                if metrics_path.is_file():
                    metrics_path = artifact_path(folder, manifest.metrics_file, ".json")
                    metrics = json.loads(metrics_path.read_text()).get("validation", {})
                    if not isinstance(metrics, dict) or any(not isinstance(value, dict) for value in metrics.values()):
                        raise ValueError("Validation metrics must be keyed by model name")
                registry.bundles[manifest.target] = Bundle(manifest, models, scalers, metrics)
            except Exception:
                registry.unavailable_bundles += 1
                logger.exception("Cannot activate model bundle %s", manifest_path)
        return registry

    @property
    def ready(self):
        return any(bundle.models for bundle in self.bundles.values())

    def capabilities(self, data):
        columns = available_targets(data)
        eligible = {name: bundle for name, bundle in self.bundles.items() if name in columns and (name != "revenue" or bundle.manifest.currency == data.normalized.currency.iloc[0])}
        # The initial frontend task is daily order count; future target selection
        # can request this endpoint again with a target query parameter.
        primary = eligible.get("order_count") or next(iter(eligible.values()), None)
        model_items = []
        if primary:
            if primary.manifest.best_model in primary.models:
                model_items.append({"value": "best", "label": "Best Performing Model (Recommended)"})
            model_items.extend({"value": name, "label": name.upper()} for name in primary.models)
        return {
            "targets": [{"value": name, "label": label, "disabled": name not in eligible,
                         "reason": None if name in eligible else "Required columns or a compatible trained model are unavailable."} for name, label in TARGET_LABELS.items()],
            "intervals": [{"value": "daily", "label": "Daily"},
                          {"value": "weekly", "label": "Weekly", "disabled": True, "reason": "A native weekly model is required."},
                          {"value": "monthly", "label": "Monthly", "disabled": True, "reason": "A native monthly model is required."}],
            "horizons": [{"value": str(step), "label": str(step) + " Days"} for step in (primary.manifest.horizons if primary else [7, 14, 30])],
            "models": model_items, "models_ready": bool(primary),
            "min_history": primary.manifest.min_history if primary else 30,
            "column_availability": {name: name in columns for name in TARGET_LABELS},
            "filters": {name: {"available": bool(data.mapping.get(name)), "supported": False,
                               "reason": "Only global-scope trained models are supported."} for name in ("category", "product_id", "region")},
            "disabled_reason": None if primary else "No compatible trained model is loaded. Upload validation remains available.",
        }

    def predict(self, data, request):
        if data.normalized is None:
            raise APIError(422, "MAPPING_REQUIRED", "Confirm the required column mappings first.", "mapping")
        if request.target not in available_targets(data):
            raise APIError(422, "UNSUPPORTED_TARGET", "Required target columns are unavailable.", "target")
        if request.interval != "daily":
            raise APIError(422, "UNSUPPORTED_INTERVAL", "This release supports native daily models only.", "interval")
        if request.horizon_steps not in (7, 14, 30):
            raise APIError(422, "UNSUPPORTED_HORIZON", "Choose 7, 14, or 30 daily steps.", "horizon_steps")
        if any(getattr(request.filters, name) is not None for name in ("category", "product_id", "region")):
            raise APIError(422, "UNSUPPORTED_FILTER", "The current global model cannot forecast category, product, or region subsets.", "filters")
        bundle = self.bundles.get(request.target)
        if bundle is None:
            raise APIError(503, "MODEL_UNAVAILABLE", "No trained model bundle is available for this target.", "model")
        manifest = bundle.manifest
        selected = manifest.best_model if request.model == "best" else request.model
        if selected not in bundle.models:
            raise APIError(503, "MODEL_UNAVAILABLE", "The selected trained model is unavailable.", "model")
        if request.horizon_steps not in manifest.horizons:
            raise APIError(422, "UNSUPPORTED_HORIZON", "This bundle does not support the requested horizon.", "horizon_steps")
        if request.target == "revenue" and data.normalized.currency.iloc[0] != manifest.currency:
            raise APIError(422, "INCOMPATIBLE_CURRENCY", "Dataset currency does not match the trained revenue model.", "target")
        series = aggregate_daily(data, request.filters, request.target, manifest.min_history)
        try:
            with bundle.lock:
                values = recursive_forecast(series.to_numpy(), bundle.models[selected], bundle.scalers[selected], manifest.lookback, request.horizon_steps, selected, manifest.postprocessing)
        except Exception:
            logger.exception("Inference failed for %s/%s", request.target, selected)
            raise APIError(503, "INFERENCE_FAILED", "The trained model could not generate a valid forecast.", "model")
        future = pd.date_range(start=series.index[-1] + pd.Timedelta(days=1), periods=len(values), freq="D")
        metrics = bundle.metrics.get(selected, {})
        validation_metrics = {key: float(value) for key, value in metrics.items() if key in ("mae", "rmse") and isinstance(value, (float, int)) and np.isfinite(value) and value >= 0} or None
        return {
            "dataset_id": request.dataset_id,
            "configuration": {"target": request.target, "interval": request.interval, "horizon_steps": str(request.horizon_steps), "model": request.model,
                              "start_date": series.index[0].date().isoformat(), "end_date": series.index[-1].date().isoformat(),
                              "category": None, "product_id": None, "region": None},
            "requested_model": request.model, "resolved_model": selected, "artifact_version": manifest.version,
            "unit": manifest.unit, "currency": manifest.currency, "interval": request.interval, "horizon_steps": len(values),
            "forecast_start": future[0].date().isoformat(), "forecast_end": future[-1].date().isoformat(),
            "history": [{"date": day.date().isoformat(), "value": float(value)} for day, value in series.items()],
            "forecast": [{"date": day.date().isoformat(), "value": value} for day, value in zip(future, values)],
            "warnings": [*data.warnings, "Stored validation metrics describe the training evaluation, not accuracy measured on this upload."],
            "validation_metrics": validation_metrics,
        }
