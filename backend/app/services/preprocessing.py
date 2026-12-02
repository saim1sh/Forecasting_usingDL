"""Shared daily aggregation and model transforms; notebooks can import these."""
import numpy as np
import pandas as pd
from ..errors import APIError


def aggregate_daily(data, filters, target, min_history):
    if data.normalized is None:
        raise APIError(422, "MAPPING_REQUIRED", "Confirm the required column mappings first.", "mapping")
    start = filters.start_date.isoformat() if filters.start_date else data.date_bounds["start"]
    end = filters.end_date.isoformat() if filters.end_date else data.date_bounds["end"]
    if start > end or start < data.date_bounds["start"] or end > data.date_bounds["end"]:
        raise APIError(422, "INVALID_DATE_RANGE", "Choose an ordered date range within complete historical bounds.", "filters")
    frame = data.normalized
    for name in ("category", "product_id", "region"):
        value = getattr(filters, name)
        if value is not None:
            if name not in frame:
                raise APIError(422, "UNSUPPORTED_FILTER", "This dataset has no column for the selected filter.", "filters." + name)
            frame = frame[frame[name] == value]
    frame = frame[(frame.date >= start) & (frame.date <= end)]
    if frame.empty:
        raise APIError(422, "EMPTY_SELECTION", "No observations match the selected historical data.", "filters")
    if target == "order_count":
        series = frame.groupby("date").order_id.nunique()
    elif target in frame:
        series = frame.groupby("date")[target].sum()
    else:
        raise APIError(422, "UNSUPPORTED_TARGET", "The selected target is missing its required columns.", "target")
    calendar = pd.date_range(start=start, end=end, freq="D")
    missing = calendar.difference(series.index)
    if len(missing) and not data.coverage_confirmed:
        raise APIError(422, "COVERAGE_CONFIRMATION_REQUIRED", "Some dates have no rows. Confirm complete source coverage before treating missing days as zero sales.", "filters", {"missing_days": len(missing)})
    series = series.reindex(calendar, fill_value=0).astype(float)
    if len(series) < min_history:
        raise APIError(422, "INSUFFICIENT_HISTORY", "The selected data has too few complete days for this model.", "filters", {"minimum": min_history, "available": len(series)})
    if not np.isfinite(series.to_numpy()).all():
        raise APIError(422, "INVALID_AGGREGATION", "Aggregated values must be finite.", "target")
    return series


def transform_window(series, scaler, lookback):
    window = np.asarray(series, dtype=float).reshape(-1, 1)[-lookback:]
    if len(window) != lookback:
        raise APIError(422, "INSUFFICIENT_HISTORY", "Not enough values for the model lookback.", "filters")
    transformed = np.asarray(scaler.transform(window), dtype=float)
    if transformed.shape != window.shape or not np.isfinite(transformed).all():
        raise ValueError("The scaler returned an incompatible transform")
    return transformed


def recursive_forecast(series, model, scaler, lookback, horizon, architecture, postprocessing):
    window = transform_window(series, scaler, lookback)
    values = []
    for _ in range(horizon):
        inputs = window.reshape(1, lookback) if architecture == "ann" else window.reshape(1, lookback, 1)
        # Keras direct calls avoid creating a tf.data pipeline on every step.
        if callable(model) and hasattr(model, "trainable_variables"):
            structured_inputs = [inputs] if isinstance(getattr(model, "input", None), (list, tuple)) else inputs
            prediction = model(structured_inputs, training=False)
        else:
            prediction = model.predict(inputs, verbose=0)
        output = np.asarray(prediction, dtype=float)
        if output.size != 1 or not np.isfinite(output).all():
            raise ValueError("The model must return one finite next-step value")
        decoded = np.asarray(scaler.inverse_transform(output.reshape(1, 1)), dtype=float)
        if decoded.shape != (1, 1) or not np.isfinite(decoded).all():
            raise ValueError("The scaler returned an incompatible inverse transform")
        value = max(float(decoded[0, 0]), postprocessing.clip_min)
        if postprocessing.round_decimals is not None:
            value = round(value, postprocessing.round_decimals)
        values.append(value)
        feedback = np.asarray(scaler.transform(np.array([[value]])), dtype=float)
        if feedback.shape != (1, 1) or not np.isfinite(feedback).all():
            raise ValueError("Invalid feedback transform")
        window = np.vstack((window[1:], feedback))
    return values
