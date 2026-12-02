"""Prediction and CSV export HTTP endpoints."""
import csv
import io
from fastapi import APIRouter, Request
from fastapi.responses import Response

from ..schemas import ForecastRequest, ForecastResponse

router = APIRouter(prefix="/forecasts", tags=["forecasts"])


@router.post("", response_model=ForecastResponse, status_code=201)
def create_forecast(body: ForecastRequest, request: Request):
    store = request.app.state.store
    entry = store.get_dataset(body.dataset_id)
    result = request.app.state.registry.predict(entry.value, body)
    return store.add_forecast(entry, result)


def safe_text(value):
    text = str(value or "")
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@", "\t", "\r", "\n")) or text.startswith(("\t", "\r", "\n")) else text


@router.get("/{forecast_id}/export")
def export_forecast(forecast_id: str, request: Request):
    result = request.app.state.store.get_forecast(forecast_id).value
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["date", "predicted_value", "target", "unit", "currency", "interval", "model", "artifact_version"])
    for point in result["forecast"]:
        writer.writerow([point["date"], point["value"], *[safe_text(value) for value in (
            result["configuration"]["target"], result["unit"], result.get("currency"), result["interval"], result["resolved_model"], result["artifact_version"]) ]])
    return Response(stream.getvalue(), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="forecast.csv"'})
