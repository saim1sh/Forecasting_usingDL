# Simple E-commerce Sales Forecasting Tool

This is the project's entry point. The workflow is CSV upload → historical data and forecast settings → Predict → chart and CSV results.

## Current status

The frontend is implemented in Next.js App Router using JavaScript, official shadcn/ui components, and Recharts. It includes browser-local CSV inspection, column mapping, a clearly labeled sample forecast walkthrough, and a configurable API adapter. The FastAPI backend is implemented under `backend/`, including CSV validation, mapping, temporary storage, capabilities, inference adapters, and export. The uploaded Olist data is prepared in `data/processed/olist_normalized.csv`. All three planned notebooks have been executed, and trained ANN/LSTM/GRU artifacts are available locally in `backend/artifacts/order_count_daily/v1/`. LSTM is the validation-selected deep-learning model; the seasonal-naive baseline has lower MAE than that selected model in this experiment. Notebook/API parity is verified for all models and horizons. The local frontend is configured through `.env.local` to connect to `http://localhost:8000`; run the API to enable real predictions. See [README](./README.md) for setup and verification details.

## Documentation

- [Frontend](./front-end.md): three sections, shadcn/ui theme, components, and interactions.
- [API](./API.md): upload, validation, prediction, and response contracts.
- [Dataset](./dataset.md): Olist preparation, CSV schema, mapping, and filters.
- [Model](./model.md): ANN/LSTM/GRU, scalers, and inference compatibility.
- [Evaluation](./evaluation.md): chronological splits, baselines, and best-model selection.
- [File structure](./structure.md): shared layout and frontend/Python folder responsibilities.
- [Implementation roadmap](./roadmap.md): implementation stages and acceptance criteria.
- [README](./README.md): starter setup and development commands.

## Scope and technology

- Frontend: Next.js App Router, JavaScript, Tailwind CSS, and shadcn/ui.
- Visualization: shadcn Chart with Recharts.
- API: Python, FastAPI, and pandas.
- Training: Jupyter notebooks and TensorFlow/Keras.
- Artifacts: `.keras` models, trusted `.pkl` scalers, and JSON manifests/metrics.
- Dataset: one normalized CSV prepared from Olist.

Authentication, user management, an admin panel, a database, dashboard metrics, and a frontend training interface are outside the scope. The API will retain uploads temporarily. History and Saved pages keep dataset metadata and forecast snapshots locally in the browser; raw CSV uploads are not retained there.

## First working version

The `/` page contains Upload, Configuration, and Result sections. `/history` and `/saved` provide browser-local forecast history and favorites under the same shared layout. The first task is all-category daily order-count forecasting with 7/14/30-day horizons. ANN, LSTM, and GRU will be compared on the same task. Validation scores will determine the recommended model.

Quantity, revenue, category/product/region filters, and weekly/monthly options will be enabled only when suitable data **and** compatible model artifacts exist. Having a column and being able to forecast its filtered series reliably are separate requirements.

## Recommended improvements

1. Prepare a documented schema in a notebook rather than treating raw Olist files as universal upload-ready CSVs. Ask users to confirm ambiguous column mappings.
2. Use the date range only to select historical input. Start the forecast after the last complete interval in the selected history.
3. Display the best model's name and validation metric. Do not imply that a new best model is discovered for every uploaded CSV.
4. Explain insufficient history, unsupported filters, or missing artifacts instead of displaying fabricated results.
5. Include a seasonal-naive baseline alongside ANN/LSTM/GRU to measure improvement.
6. Define quantity, unique orders, and item revenue separately, avoiding double counting during joins.
7. Label sample data in UI previews. Remove the preview disclaimer when actual prediction is connected.

## Overall flow

```text
Olist raw CSVs → notebook preparation → normalized CSV
                                             ↓
Upload → validate/map columns → select supported settings
                                             ↓
Filter → aggregate → validate history → load model/scaler
                                             ↓
Forecast JSON → historical + predicted chart → CSV export
```

Implementation details belong in the linked documents. Add services or UI libraries only when needed to keep the project small. Keep all project Markdown files in `Docs/` and write documentation, code comments, and interface copy in English, even when instructions are given in Bengali.
