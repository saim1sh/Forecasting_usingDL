# Models and inference

[← Project overview](./project.md) · [Dataset](./dataset.md) · [Evaluation](./evaluation.md)

## Initial task

Compare ANN, LSTM, and GRU on all-category daily order counts. Give every model the same input history and forecast task. Start with a candidate lookback of 30 complete days; select the final value through validation and freeze it in the manifest.

Keep the initial scope univariate: past target values → next-day target. Use recursive inference, feeding predictions back into the input window, for horizons up to 30 days. Errors may increase with the horizon; report 7/14/30-day evaluation separately.

- ANN: flattened lag window.
- LSTM/GRU: sequences shaped `(samples, lookback, 1)`.
- Fit the scaler only on the training partition; transform validation, test, and uploaded data without refitting.
- Return non-negative values after inverse transformation. Apply identical rounding/clipping rules during evaluation and inference. Expected counts may remain decimal in charts and CSV exports.

## Artifact bundle

Use a versioned folder for each task/model bundle:

```text
backend/artifacts/order_count_daily/v1/
├── ann.keras
├── lstm.keras
├── gru.keras
├── scaler.pkl
├── manifest.json
└── metrics.json
```

A shared scaler is valid only when all bundled models use the same preprocessing/scaler. Otherwise, store model-specific scalers. Load only trusted project-owned `.pkl` files; users cannot upload models or scalers.

The `manifest.json` will contain:

- Version, schema version, target, interval, unit, and currency applicability.
- Model/scaler filenames, feature order, input shape, and lookback.
- Minimum history: at least the lookback, or a higher validated threshold.
- Supported horizons: `[7, 14, 30]` daily steps.
- Training date bounds, source/preparation policy, and complete-period convention.
- Supported scope/filters: initially global/all-category, with subset prediction disabled.
- Inference strategy, postprocessing rules, and library versions.
- Validation-selected `best_model` and metric reference.

## Prediction pipeline

1. Validate the dataset and selection against artifact capabilities.
2. Apply the historical range and supported filters using shared preprocessing.
3. Check series regularity, complete intervals, lookback, and data quality.
4. Transform using the bundle's scaler and create the selected model's input shape.
5. Run recursive prediction for the requested steps, then inverse-transform and apply documented postprocessing.
6. Generate future timestamps after the last complete interval in the selected history.
7. Return results with the model version, resolved model name, and configuration.

`best` refers to the stored validation winner for the task. Uploading data will not trigger training or model comparison. Do not claim measured accuracy on uploaded data without future actual values.

## Later capabilities

Revenue/quantity require their own models and scalers. Weekly/monthly forecasting requires training at those intervals and suitable minimum history. Category/product/region support requires approved subset-specific bundles or a shared model trained and validated for those scopes. Filtering an arbitrary series does not make it compatible with a global model.

If artifacts are missing, report readiness status and disable Predict. Never substitute sample results for a failed inference and report success.

## Implemented serving contract

`backend/app/services/inference.py` now discovers trusted bundles and runs recursive inference through the shared transforms in `preprocessing.py`. The exact machine-readable schema is `ArtifactManifest` in `backend/app/schemas.py`, with a non-active example at `backend/artifacts/manifest.example.json`.

Use one active `manifest.json` per target, recording `models` as a mapping from architecture to `file`, `input_shape`, and optional `scaler`. The bundle-level scaler is the default. Set actual training dates, versions, policies, lookback, and validation-selected best model rather than copying the example’s placeholders. Put measured metrics under the `validation` key in `metrics.json`. The executed notebooks now produce actual trained artifacts and measured scores under `backend/artifacts/order_count_daily/v1/`. The `.keras` and `.pkl` binaries are local/gitignored; the manifest and metrics describe the measured run.

The current runtime accepts daily/global bundles, univariate `value` features, recursive 7/14/30-day horizons, and non-negative postprocessing. Revenue requires a matching currency; quantity/revenue remain unavailable without their own compatible artifacts. Weekly/monthly and subset models require additional validated serving support. Missing dependencies or incompatible bundles leave upload validation operational and prediction unavailable. See [API setup](./API.md#model-bundles).

## Executed first experiment

The normalized series spans 2017-02-01 through 2018-07-31 (546 days). Models are fitted on the first 382 days only, with 81 validation days and 83 held-out test days. The 30-day lookback was predeclared; this run is not an exhaustive hyperparameter search. ANN used 51 epochs with best weights from epoch 41; LSTM used 41 epochs with best weights from epoch 31; GRU reached the 60-epoch cap with best weights at epoch 60.

LSTM is selected using validation MAE across 7/14/30-day rolling forecasts. Its mean validation MAE is 37.138 orders and mean test MAE is 57.967 orders. The seasonal-naive baseline achieves 29.789 and 57.121 respectively, so the selected deep-learning model does not improve on baseline MAE. GRU has lower test MAE than LSTM but is not selected using test results. See `metrics.json` for all horizon-specific results.

Serving retains each model’s original training-partition weights; there is no full-history refit hidden behind the evaluation scores. `parity.json` checks all three models at all three horizons against the saved notebook predictions and CSV exports. These are historical Olist experiments, not forecasts for current retail activity.

## Measured Olist experiment

The executed notebooks use the fixed 2017-02-01–2018-07-31 window. Training is 2017-02-01–2018-02-17 (382 days), validation is 2018-02-18–2018-05-09 (81 days), and test is 2018-05-10–2018-07-31 (83 days). The scaler is fitted only on the training values. Test values do not participate in fitting, early stopping, or the best-model decision.

Validation mean MAE across horizons: seasonal-naive 29.789, ANN 46.064, LSTM 37.138, GRU 37.430 orders. Test mean MAE: seasonal-naive 57.121, ANN 75.568, LSTM 57.967, GRU 56.190 orders. LSTM remains the validation-selected deep-learning model even though GRU scores better on the test partition. The baseline beats the selected LSTM on MAE in both partitions.

For each partition/model, evaluation uses 11 origins at 7 days, 10 origins at 14 days, and 8 origins at 30 days, with a seven-day origin stride. Horizon errors are pooled within each horizon, then the three horizon MAEs/RMSEs are averaged equally. Overlapping-origin errors are correlated; no uncertainty bands or significance claims are made. See `backend/artifacts/order_count_daily/v1/metrics.json` and the executed notebook for complete scores and dates.

The final notebook verifies real exported `.keras` models against the API at nine model/horizon combinations and checks CSV value parity. This run is a baseline experiment, not evidence that deep learning is universally superior. Any further tuning should use training/validation and a newly reserved test period rather than repeatedly optimizing against these reported test results.

## Prepared uploaded Olist dataset

The nine supplied CSVs were moved unchanged from `backend/Olist dataset/` to `data/raw/` to match the project structure. `01_prepare_olist.ipynb` records filenames, column names, row counts, and SHA-256 hashes without displaying private customer/review rows.

The normalized output is `data/processed/olist_normalized.csv` (11,022,383 bytes), containing 101,825 item rows, 89,110 unique delivered orders, and BRL 12,230,652.13 item merchandise revenue. It includes only 2017-02-01–2018-07-31; the selected 546-day window contains orders on every day, so no missing dates were zero-filled. The fixed cutoff excludes sparse launch-period data and the partial August tail before model selection. Coverage completeness remains a source/preparation assumption.

Only the item/order/product/category/region fields needed by the normalized schema are exported. Customer identifiers, ZIP codes, city, geolocation, review text, payment rows, and seller identifiers are excluded. Joins are checked as many-to-one, and item count, unique-order count, duplicate keys, and revenue totals are verified against the source selections.

`preparation.json` stores the audit and source hashes; `daily_order_count.csv` stores the shared-preprocessing daily target. The five-row `data/sample/olist_schema_example.csv` demonstrates schema only and is too short for prediction. Upload the full normalized CSV in the frontend for actual forecasts.
