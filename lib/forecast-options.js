export const DEFAULT_CONFIG = {
  target: "order_count",
  interval: "daily",
  horizon_steps: "7",
  model: "best",
  start_date: "",
  end_date: "",
};

export const MODEL_LABELS = {
  best: "Best Performing Model (Recommended)",
  ann: "ANN",
  lstm: "LSTM",
  gru: "GRU",
};

export const SAMPLE_OPTIONS = {
  targets: [
    { value: "order_count", label: "Daily Order Count" },
    { value: "quantity", label: "Daily Sales Quantity", disabled: true },
    { value: "revenue", label: "Daily Revenue", disabled: true },
  ],
  intervals: [
    { value: "daily", label: "Daily" },
    { value: "weekly", label: "Weekly", disabled: true },
    { value: "monthly", label: "Monthly", disabled: true },
  ],
  horizons: [7, 14, 30].map((value) => ({ value: String(value), label: `${value} Days` })),
  models: Object.entries(MODEL_LABELS).map(([value, label]) => ({ value, label })),
  min_history: 30,
};

export function normalizeOptions(options = {}) {
  const normalize = (items = []) => items.map((item) => typeof item === "object"
    ? { ...item, value: String(item.value), label: item.label || String(item.value) }
    : { value: String(item), label: MODEL_LABELS[item] || String(item) });
  return {
    targets: normalize(options.targets),
    intervals: normalize(options.intervals),
    horizons: normalize(options.horizons),
    models: normalize(options.models),
    min_history: options.min_history || 30,
  };
}

// Keep selections made before upload when the dataset's capabilities allow them.
export function configureForDataset(current, dataset, options) {
  const choose = (items, selected, fallback) => items.find((item) => item.value === selected && !item.disabled)?.value
    || items.find((item) => item.value === fallback && !item.disabled)?.value
    || items.find((item) => !item.disabled)?.value || "";
  return {
    ...DEFAULT_CONFIG,
    target: choose(options.targets, current.target, DEFAULT_CONFIG.target),
    interval: choose(options.intervals, current.interval, DEFAULT_CONFIG.interval),
    horizon_steps: choose(options.horizons, current.horizon_steps, DEFAULT_CONFIG.horizon_steps),
    model: choose(options.models, current.model, DEFAULT_CONFIG.model),
    start_date: dataset.date_bounds?.start || "",
    end_date: dataset.date_bounds?.end || "",
  };
}
