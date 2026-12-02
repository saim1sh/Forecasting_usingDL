# E-commerce Sales Forecasting

Start with [project.md](./project.md) for the project scope and topic-specific documentation. Run commands from the repository root.

## Frontend status

Implemented with Next.js App Router, JavaScript, Tailwind CSS, official shadcn/ui components, and Recharts:

- Main page with dataset upload, forecast configuration, and forecast result sections.
- History and Saved pages with heart favorites, saved-first priority, and browser-local persistence.
- Shared root layout, neutral light/dark theme, responsive form, and accessible controls.
- CSV upload/drop, a 20 MiB file limit, automatic column suggestions, mapping confirmation, and a five-row preview.
- Local validation for required values, dates, duplicate item keys, numeric values, and consistent currency.
- Daily order-count configuration with 7/14/30-day horizons and historical date bounds.
- Historical dates support direct entry, shadcn calendars, optional-date defaults, endpoint adjustment, selected-day counts, and a full-range reset.
- A sample dataset walkthrough with a clearly labeled illustrative chart, result table, and sample CSV export.
- An optional FastAPI adapter with request cancellation, stale-response protection, and service error messages.

The FastAPI backend, three executed Olist notebooks, and local trained ANN/LSTM/GRU artifacts are available. The frontend is configured through `.env.local` to use the backend at `http://localhost:8000`. Upload `data/processed/olist_normalized.csv` to generate real daily order-count forecasts when the backend is running. Sample values are illustrative; selecting ANN/LSTM/GRU in the sample does not run those models or imply an accuracy ranking. The historical section explains the current all-data scope; subset filter controls will be enabled when compatible model support is implemented.

## Run locally

```bash
npm ci
npm run dev
```

Open [http://localhost:3000](http://localhost:3000). Select **Use sample dataset**, adjust the historical range or duration, and select **Predict** to explore the result preview.

To serve a production build:

```bash
npm run build
npm run start
```

The build uses `next/font` to fetch and optimize Geist fonts; the initial build requires network access. No authentication or database setup is required.

## History and Saved

The navbar links to `/history` and `/saved`. Successfully validated uploads appear in History; completed forecasts add their model, settings, predicted total, chart, and exportable values. Select the heart to save or unsave an entry. Saved entries appear first in History and are collected on Saved.

History is stored in localStorage on this browser/origin; refreshing preserves it, while clearing site data removes it. It does not sync across devices. Raw CSV rows are not retained. Up to 50 entries are kept within a 2 MiB application budget, preserving saved entries and removing older unsaved ones first. Archived charts keep the latest 60 historical points and all forecast points; their CSV exports do not require the original API session. Sample results stay explicitly labeled.

## Run the backend

```bash
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements-training.txt
backend/.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Open [API docs](http://localhost:8000/docs) or [health](http://localhost:8000/health). The local trained bundle loads at startup and enables real prediction. On a fresh checkout, reproduce the artifacts using the notebooks, since `.keras`/`.pkl` files and raw/processed data are gitignored. Without them, upload validation still works and prediction returns `503 MODEL_UNAVAILABLE`. These ranges support Python 3.9–3.12; local testing used Python 3.9.

```bash
backend/.venv/bin/python -m pytest backend/tests -q
```

See [API.md](./API.md) for declaration fields, complete-day/gap policies, cache limits, artifact setup, and error codes. Do not use multiple workers with the process-local cache. The core/test snapshot is `backend/requirements-lock.txt`; the complete executed training environment is `backend/requirements-training-lock.txt`.

## Connect the API

Copy `.env.example` to `.env.local` and set the service URL:

```dotenv
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Restart the development server after changing the variable. Configure backend CORS to allow the frontend origin. The sample walkthrough remains local even when a service URL is configured.

The frontend adapter in `lib/api.js` follows [API.md](./API.md). The expected metadata shape is:

```json
{
  "dataset_id": "opaque-id",
  "columns": ["date", "order_id", "order_item_id"],
  "mapping": {"date": "date", "order_id": "order_id", "order_item_id": "order_item_id"},
  "row_count": 1000,
  "preview": [],
  "date_bounds": {"start": "2018-01-01", "end": "2018-03-31"},
  "requires_mapping": false,
  "warnings": []
}
```

The options endpoint returns `targets`, `intervals`, `horizons`, and `models` as arrays of `{value, label, disabled?}` objects, plus `min_history`. Horizon values are interval counts represented as strings, for example `"7"`. Primitive array values are also accepted. This frontend release supports the documented daily/global task; subset controls are not enabled by column presence alone.

Mapping requests send `{"mapping": {...}}`. Forecast responses use `history`/`forecast` arrays of `{date, value}`, the resolved model, forecast bounds, horizon, interval, unit/currency, warnings, and configuration as described in [API.md](./API.md). The implemented FastAPI metadata and options contracts match this adapter. Live model integration is verified against the locally exported trained Olist bundle. Historical gaps require an explicit coverage declaration through the API; the frontend does not automatically assert complete source coverage.

## Components and delivery

Official component source was fetched from the [shadcn/ui registry](https://ui.shadcn.com/docs/registry) using its CDN-backed CLI and stored in `components/ui/`. Components share the project helper in `lib/utils.js`. [Theme variables](https://ui.shadcn.com/docs/theming) are in `app/globals.css`; [shadcn Chart](https://ui.shadcn.com/docs/components/chart) provides the Recharts container and tooltip.

React components are bundled by Next.js rather than injected as separate runtime CDN scripts, preserving one React runtime and the documented shared theme. No additional UI kit or chart platform is used.

## Verification

```bash
npm run lint
npm test
npm run build
```

Twenty-four focused tests cover compiled HistoricalData rendering with missing or invalid dataset bounds, optional historical dates, date crossing/reset behavior, prediction date resolution, configuration selection preservation and capability fallback, history persistence, independent forecast snapshots, saved priority, retention/storage failures, plus date parsing, unique-order aggregation, duplicates/numeric validation, ambiguous mappings, quoted/malformed CSVs, required-column mapping, historical range limits, and sample forecast dates/labels.

The production build, lint checks, and tests pass. A live HTTP check confirms actual Olist upload, recommended-model LSTM prediction, CSV export, and configured CORS. The backend has 38 passing contract/inference/cache/leakage tests. All three exported TensorFlow models are checked against notebook predictions at 7/14/30-day horizons, with matching CSV exports. Browser-based UI interaction checks remain unverified because browser access is unavailable.

## Reproduce the Olist experiment

The supplied source files are in `data/raw/`, following [structure.md](./structure.md). Run all three notebooks with the project environment:

```bash
backend/.venv/bin/python notebooks/run_pipeline.py
```

Execute an individual stage using `--stage 1`, `--stage 2`, or `--stage 3` after its prerequisites. Outputs include the normalized CSV and audit in `data/processed/`, executed notebooks in `notebooks/`, and the versioned serving bundle in `backend/artifacts/order_count_daily/v1/`. Raw/processed datasets and model/scaler binaries remain local/gitignored.

The experiment uses 101,825 item rows representing 89,110 unique delivered orders over 546 days (2017-02-01–2018-07-31). Models use 382 training days, 81 validation days, and 83 test days, with a 30-day lookback and a train-only scaler. LSTM wins the deep-learning validation comparison, but seasonal-naive achieves lower MAE than the selected LSTM on validation and test. These limitations and all measured scores are recorded in [evaluation.md](./evaluation.md) and `metrics.json`. No current/live retail forecast is implied by this historical dataset.
