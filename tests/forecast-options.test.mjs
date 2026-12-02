import { test } from "node:test";
import assert from "node:assert/strict";
import { configureForDataset, DEFAULT_CONFIG, SAMPLE_OPTIONS } from "../lib/forecast-options.js";

const dataset = { date_bounds: { start: "2018-01-01", end: "2018-03-31" } };

test("keeps model and duration selected before a sample or local CSV is uploaded", () => {
  const selected = { ...DEFAULT_CONFIG, model: "gru", horizon_steps: "30" };
  const config = configureForDataset(selected, dataset, SAMPLE_OPTIONS);
  assert.equal(config.model, "gru");
  assert.equal(config.horizon_steps, "30");
  assert.equal(config.start_date, dataset.date_bounds.start);
  assert.equal(config.end_date, dataset.date_bounds.end);
});

test("uses supported backend defaults when prior selections are unavailable", () => {
  const capabilities = { ...SAMPLE_OPTIONS, models: [{ value: "lstm", label: "LSTM" }], horizons: [{ value: "14", label: "14 Days" }] };
  const config = configureForDataset({ ...DEFAULT_CONFIG, model: "gru" }, dataset, capabilities);
  assert.equal(config.model, "lstm");
  assert.equal(config.horizon_steps, "14");
});

test("never selects disabled options or invents an available backend model", () => {
  const config = configureForDataset({ ...DEFAULT_CONFIG, target: "revenue", interval: "weekly" }, dataset, { ...SAMPLE_OPTIONS, models: [] });
  assert.equal(config.target, "order_count");
  assert.equal(config.interval, "daily");
  assert.equal(config.model, "");
});
