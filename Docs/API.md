# FastAPI contract

[← Project overview](./project.md) · [Dataset](./dataset.md) · [Model](./model.md)

This API contract is implemented under `backend/app/`. Upload and validation work without TensorFlow; prediction requires compatible trained bundles. Interactive endpoint documentation is available at `http://localhost:8000/docs` when the service is running. The frontend uses Next.js and the backend uses FastAPI. One backend process/worker is sufficient for the local assignment setup.

## GET /health

Report API availability and `models_ready`. Upload validation may work without artifacts; prediction requires them.

## POST /datasets

Accept `multipart/form-data` with a `file` field. Enforce a maximum of 20 MiB through streaming/read limits and parse the CSV content in addition to checking its extension. Return an ephemeral opaque `dataset_id` after schema validation.

Successful uploads return HTTP `201`. Response fields: `dataset_id`, `expires_at`, `schema_version`, `row_count`, detected columns/mapping candidates, missing fields, a preview of at most 5 rows, complete date bounds, available target columns/filter values, warnings, and `requires_mapping`.

If mapping remains uncertain, retain the ID but block forecasting until mapping is finalized. Bound category/product value previews; retrieve larger lists through the options endpoint.

Optional multipart declarations: `date_format`, `coverage_confirmed` (default `false`), `complete_start_date`, and `complete_end_date`. Date-only normalized records are treated as complete-day observations under the documented preparation convention. With timestamps, the first and last observed days are excluded unless explicit complete bounds are declared. `observed_date_bounds` retains the original observed range.

A 20 MiB file cap is enforced during reads, with an additional streamed request-body cap of 20 MiB plus 64 KiB for multipart overhead. CSVs are also limited to 250,000 rows, 64 columns, and 2,000,000 cells to bound parsing complexity. Invalid UTF-8, binary content, duplicate/empty headers, malformed rows, inconsistent order dates, duplicate item keys, and invalid numbers/currencies are rejected.

## PATCH /datasets/{dataset_id}/mapping

Accept canonical-field-to-source-column mappings and revalidate required fields. Return normalized metadata on success. Require an explicit date format when dates are ambiguous. The body is `{"mapping": {"date": "purchase_date"}, "date_format": "%d/%m/%Y"}`; omitted mappings retain their current values. Optional `coverage_confirmed` and complete-bound declarations may also be updated here. Failed updates leave the prior mapping unchanged. Successful remapping invalidates the dataset’s cached forecast exports and preserves the original dataset expiry.

## GET /datasets/{dataset_id}/options

Combine finalized mappings with installed artifact manifests to return targets, intervals, models, horizons, filters, and disabled reasons. For filter values, accept optional `field`, `q`, and `limit` parameters, with a maximum limit of 100.

Expose column availability separately from model capability so the UI can explain why a subset is unsupported even when its column exists.

Missing calendar dates are not filled with zero unless `coverage_confirmed=true` declares complete source coverage. Otherwise prediction returns `422 COVERAGE_CONFIRMATION_REQUIRED`. This declaration can be provided on upload or through the mapping endpoint. The existing frontend does not automatically make that assertion; callers must confirm source coverage explicitly through the API when gaps exist.

Model capabilities describe installed artifacts separately from `column_availability`. The initial supported serving task is daily/global forecasting; category/product/region requests return `422 UNSUPPORTED_FILTER`. Weekly/monthly serving is not enabled. The options response includes `models_ready`, `disabled_reason`, and per-filter reasons.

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

Successful predictions return HTTP `201`. A successful response contains:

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
- `422`: invalid CSV/mapping/date range, insufficient history, unconfirmed missing-day coverage, unsupported target/filter/horizon, or dataset/cache capacity reached.
- `410`: expired dataset or forecast.
- `404`: unknown ID.
- `503`: missing model bundle or unavailable model.
- `500`: unexpected failure; log diagnostic details server-side without exposing stack traces to clients.

## Temporary storage and limits

Store parsed datasets and results in server memory with a 60-minute TTL, at most 5 active datasets, and a total cache budget of 200 MiB. At capacity, clear expired entries before rejecting new uploads. Forecast expiry must not exceed dataset expiry. Enforce expiration during requests and periodic cleanup. State is lost on restart; the UI should request re-upload.

This version without authentication is intended for a local/single-user demo. Opaque IDs do not replace login. Multiple workers and shared public deployment are outside the current scope and would require a revised storage/isolation plan. Allow CORS only for the configured frontend origin; keep model/scaler directories server-managed.

## Run and verify

From the repository root:

```bash
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements-training.txt
backend/.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Use `--reload` instead of multiple workers during development. Set `NEXT_PUBLIC_API_URL=http://localhost:8000` in `.env.local` and restart Next.js to connect the frontend. No environment value is changed automatically.

```bash
backend/.venv/bin/python -m pytest backend/tests -q
curl http://localhost:8000/health
curl -F file=@/path/to/normalized.csv http://localhost:8000/datasets
```

Configure `FORECAST_FRONTEND_ORIGINS` as comma-separated exact origins and `FORECAST_ARTIFACT_DIR` as a trusted bundle root. Defaults allow `http://localhost:3000` and `http://127.0.0.1:3000`. The example environment file is `backend/.env.example`; export these variables in the server shell before startup.

The tested local environment uses Python 3.9, with NumPy 1.26 for compatibility with the optional TensorFlow 2.16 stack. Use Python 3.9–3.12 for these dependency ranges. `requirements-lock.txt` records the installed core/test versions. Install `backend/requirements-ml.txt` separately when serving models; use versions matching the actual training environment.

## Model bundles

The service discovers `**/manifest.json` under its artifact root at startup. There must be only one active bundle per target. See [the manifest example](../backend/artifacts/manifest.example.json) and [model documentation](./model.md). The example is schema guidance only: its model choice/date bounds are placeholders, and it is not a usable or evaluated model bundle.

Supply actual `.keras` files and trusted `.pkl` scalers in the bundle folder. Scalers may be shared or overridden per model using the model’s `scaler` field. The loader verifies input shapes, lookback, feature order, scope, supported horizons, and declared runtime library versions. Keras loads with `compile=False` and `safe_mode=True`; scaler fitting and training never occur inside the API.

`metrics.json` may contain `{"validation": {"ann": {"mae": 1.0, "rmse": 2.0}}}`. These values illustrate the shape only; replace them with measured validation metrics. `best_model` must be the notebook’s validation-selected winner. Missing/unloadable models are reported through readiness and return `503` on prediction rather than sample results. Restart the API after replacing bundles.

Tests use explicitly synthetic model/scaler fixtures to verify HTTP contracts, aggregation, scaling/recursive feedback, shapes, bounds, errors, cache expiry/capacity, remapping, and CSV parity. Real TensorFlow artifact parity is now verified for the locally exported Olist ANN/LSTM/GRU models at all three horizons. Binaries are local/gitignored; measured results and parity checks are recorded in `backend/artifacts/order_count_daily/v1/metrics.json` and `parity.json`.

## Available trained Olist bundle

The three documented notebooks have been executed using the supplied raw dataset. `GET /health` reports `models_ready=true` after startup loads the local `order_count_daily/v1` bundle. Upload `data/processed/olist_normalized.csv` for real daily order-count prediction. LSTM is the validation-selected model; its measured mean validation MAE is 37.138 orders, versus 29.789 for seasonal-naive. This experiment does not establish a deep-learning improvement over baseline.

The frontend’s `.env.local` is configured with `NEXT_PUBLIC_API_URL=http://localhost:8000`. The sample walkthrough remains explicitly illustrative, separate from real uploaded-data predictions. The five-row schema sample is not a forecast-ready dataset.

To reproduce preparation, fitting, evaluation, export, and parity checks, install `requirements-training.txt` and run `backend/.venv/bin/python notebooks/run_pipeline.py`. `requirements-training-lock.txt` records the executed environment. Restart the API after regenerating artifacts.
