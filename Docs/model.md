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
