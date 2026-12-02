# FastAPI contract

[← Project overview](./project.md) · [Dataset](./dataset.md) · [Model](./model.md)

This is the proposed API contract; endpoints have not been implemented yet. The frontend uses Next.js and the backend uses FastAPI. One backend process/worker is sufficient for the local assignment setup.

## GET /health

Report API availability and `models_ready`. Upload validation may work without artifacts; prediction requires them.

## POST /datasets

Accept `multipart/form-data` with a `file` field. Enforce a maximum of 20 MiB through streaming/read limits and parse the CSV content in addition to checking its extension. Return an ephemeral opaque `dataset_id` after schema validation.

Response fields: `dataset_id`, `expires_at`, `schema_version`, `row_count`, detected columns/mapping candidates, missing fields, a preview of at most 5 rows, complete date bounds, available target columns/filter values, warnings, and `requires_mapping`.

If mapping remains uncertain, retain the ID but block forecasting until mapping is finalized. Bound category/product value previews; retrieve larger lists through the options endpoint.

## PATCH /datasets/{dataset_id}/mapping

Accept canonical-field-to-source-column mappings and revalidate required fields. Return normalized metadata on success. Require an explicit date format when dates are ambiguous.

## GET /datasets/{dataset_id}/options

Combine finalized mappings with installed artifact manifests to return targets, intervals, models, horizons, filters, and disabled reasons. For filter values, accept optional `field`, `q`, and `limit` parameters, with a maximum limit of 100.

Expose column availability separately from model capability so the UI can explain why a subset is unsupported even when its column exists.

## POST /forecasts

```json
{
  "dataset_id": "temporary-opaque-id",
  "target": "order_count",
  "interval": "daily",
  "horizon_steps": 7,
  "model": "best",
  "filters": {
    "start_date": "2018-01-01",
    "end_date": "2018-03-31",
    "category": null,
    "product_id": null,
    "region": null
  }
}
```

These dates illustrate the request shape. Accept them only if they satisfy actual dataset bounds and minimum history. `horizon_steps` counts intervals: days for daily, weeks for weekly, and months for monthly. The first release supports daily horizons of 7/14/30 only. Null date bounds select the corresponding boundary of available complete history.

A successful response contains:

- `forecast_id`, `dataset_id`, and normalized `configuration`.
- `requested_model`, `resolved_model`, and `artifact_version`.
- `unit`, `currency`, `interval`, `horizon_steps`, `forecast_start`, and `forecast_end`.
- `history` and `forecast`, each a list of `{date, value}` objects.
- `warnings` and optional `validation_metrics` containing numeric `mae`/`rmse` from stored validation results; this is not measured accuracy on the uploaded CSV.

Use ISO `YYYY-MM-DD` dates and finite JSON numbers. Start forecasting after the last complete interval remaining after date filtering. Do not fabricate future actual values.

## GET /forecasts/{forecast_id}/export

Return a `text/csv` attachment from the server's cached result. Columns: `date,predicted_value,target,unit,currency,interval,model,artifact_version`. Preserve numeric predictions and escape text cells to prevent spreadsheet formula injection.

## Errors

Use a consistent shape: `{"error":{"code":"INSUFFICIENT_HISTORY","message":"...","field":"filters","details":{}}}`.

- `413`: file too large.
- `422`: invalid CSV/mapping/date range, insufficient history, or unsupported target/filter/horizon.
- `410`: expired dataset or forecast.
- `404`: unknown ID.
- `503`: missing model bundle or unavailable model.
- `500`: unexpected failure; log diagnostic details server-side without exposing stack traces to clients.

## Temporary storage and limits

Store parsed datasets and results in server memory with a 60-minute TTL, at most 5 active datasets, and a total cache budget of 200 MiB. At capacity, clear expired entries before rejecting new uploads. Forecast expiry must not exceed dataset expiry. Enforce expiration during requests and periodic cleanup. State is lost on restart; the UI should request re-upload.

This version without authentication is intended for a local/single-user demo. Opaque IDs do not replace login. Multiple workers and shared public deployment are outside the current scope and would require a revised storage/isolation plan. Allow CORS only for the configured frontend origin; keep model/scaler directories server-managed.
