# Implementation roadmap

[← Project overview](./project.md) · [File structure](./structure.md)

Current progress: the frontend preview and API adapter are implemented. Lint, CSV/date tests, and a production build pass. The FastAPI service and backend contract/inference tests are now implemented. Data preparation and model training are complete for the first daily order-count task. The three executed notebooks produce local serving artifacts, real rolling-origin metrics, and nine verified model/horizon API/CSV parity checks. Browser interaction checks remain pending because browser access is unavailable.

## 1. Establish the data contract — completed

Inspect raw Olist files and define the canonical schema, included statuses, timezone, complete date bounds, and aggregation rules. Create a small sample CSV. Manually verify joins, unique order counts, and item revenue totals.

Complete when a normalized CSV can be produced, required fields are documented, and known sample totals are correct.

## 2. Train and export artifacts — completed

Train/evaluate the baseline, ANN, LSTM, and GRU for daily order counts. Use chronological splits and rolling origins. Export metrics, models/scalers, and manifests.

Complete when the comparison is reproducible for the same task and the best model can be loaded from artifacts to generate predictions. Do not fix the recommended model's name before metrics exist.

## 3. Build the simple frontend preview — implemented

Set up the shared layout and shadcn theme, followed by upload/configuration/result components. Label sample charts as previews. Include responsive layout, keyboard controls, and empty/loading/error states.

Complete when the full flow is visible on one page, unsupported settings have clear explanations, and sample output cannot be mistaken for actual prediction.

## 4. Implement FastAPI and integration — verified through the real API

Add upload validation, mapping, temporary caching, capabilities, prediction, and export endpoints. Connect the frontend to the real API. Show readiness status when models are missing.

Complete when normalized CSV upload → supported configuration → actual model forecast → CSV download works.

## 5. Focused verification and handover — automated checks complete; browser QA pending

- Check errors for invalid CSV/mapping, oversized files, and expired IDs.
- Check double counting, missing dates, and incomplete intervals in filtering/aggregation.
- Verify that insufficient history and unsupported models/filters block prediction.
- Verify that future dates follow the last selected complete interval and match the requested horizon.
- Check notebook/API prediction parity and scaler compatibility.
- Confirm chart values match downloaded CSV values and settings changes clear stale results.
- Run frontend lint/build, relevant backend tests, and mobile/keyboard manual checks.
- Update `Docs/README.md` with actual setup commands, data preparation, artifact placement, and known limits.

## Later, if evidence and time permit

Add quantity/revenue, validated subset filters, and native weekly/monthly models. Enable each capability in the UI only after its data, artifacts, and evaluation are ready. Authentication, a database, and dashboards are outside this roadmap.

The executed scope remains the first task: global daily unique delivered-order counts. Revenue, quantity, subset filters, and native weekly/monthly models remain later capabilities. The selected LSTM does not beat the seasonal-naive MAE baseline; improve models using training/validation only and reserve a fresh holdout for any subsequent experiment.
