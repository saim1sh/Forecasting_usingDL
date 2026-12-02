# Training evaluation and comparison

[← Project overview](./project.md) · [Model](./model.md) · [Dataset](./dataset.md)

## Comparison without leakage

- Split data chronologically: initially propose 70% training, 15% validation, and 15% test. Record actual boundaries in the notebook. Do not use random splits.
- Fit the scaler and training-dependent preprocessing only on the training partition.
- Use validation to select lookback, model settings, epochs, and the recommended model. Reserve the test set for final comparison.
- Give ANN/LSTM/GRU the same data, targets, horizons, and evaluation dates. Save seeds, versions, and split boundaries.
- Validation/test input windows may use earlier partitions as historical context, but actual values after the forecast origin must not enter prediction inputs.

## Baseline and metrics

For daily series, use a weekly seasonal-naive baseline that repeats the previous week's value for the same weekday. It requires at least 7 days of history. Multi-step forecasts must not access future actual values.

Use MAE as the primary metric and RMSE as secondary, both in the target's original units. MAPE can be misleading when sales include zeros, so it will not be the primary metric.

Evaluate 7/14/30-day horizons using rolling origins. Record the number of origins and their date range. Keep the model fixed at each origin and run recursive forecasting as in actual inference. Select the best deep-learning model using mean validation MAE across supported horizons; break ties using lower RMSE.

If the ANN/LSTM/GRU winner performs worse than the baseline, state that clearly in the report. “Best Performing Model” means the validation winner among the compared deep-learning candidates; it does not imply universal superiority or that the baseline was beaten. Never invent scores.

## Notebooks and outputs

- `01_prepare_olist.ipynb`: source audit, joins, duplicate checks, status policy, and normalized CSV.
- `02_train_compare.ipynb`: chronological splits, shared scaler, ANN/LSTM/GRU, and baseline.
- `03_evaluate_export.ipynb`: horizon-specific scores, actual-versus-predicted plots, and artifact/manifest export.

Record each model's MAE/RMSE, baseline results, training/validation/test dates, lookback, hyperparameters, postprocessing, and artifact version in `metrics.json` and the notebooks. After export, verify that the notebook and API produce the same predictions for the same input window.

A forecast generated from an older historical dataset covers the period after that history. Do not present it as today's live sales forecast.
