import { test } from "node:test";
import assert from "node:assert/strict";
import { historicalDayCount, resolveHistoricalRange, updateHistoricalRange, validateRange } from "../lib/dataset.js";
import { createSampleDataset, createSampleForecast } from "../lib/sample-data.js";

const bounds = { start: "2018-01-01", end: "2018-03-31" };
const selection = { start_date: "2018-02-01", end_date: "2018-02-28" };

test("optional blank dates use the dataset bounds for validation and prediction", () => {
  const range = resolveHistoricalRange({ start_date: "", end_date: "" }, bounds);
  assert.deepEqual(range, { start_date: bounds.start, end_date: bounds.end });
  assert.equal(validateRange({ start_date: "", end_date: "" }, bounds), null);
  assert.equal(historicalDayCount(range, bounds), 90);
  assert.deepEqual(resolveHistoricalRange({ start_date: "2018-02-01", end_date: "" }, bounds), { start_date: "2018-02-01", end_date: "2018-03-31" });
});

test("moving a date past the other endpoint adjusts that endpoint without locking the calendar", () => {
  assert.deepEqual(updateHistoricalRange(selection, { start_date: "2018-03-01" }, bounds), { start_date: "2018-03-01", end_date: "2018-03-01" });
  assert.deepEqual(updateHistoricalRange(selection, { end_date: "2018-01-15" }, bounds), { start_date: "2018-01-15", end_date: "2018-01-15" });
});

test("invalid direct entry stays visible for correction and is rejected", () => {
  const invalid = updateHistoricalRange(selection, { start_date: "2017-12-01" }, bounds);
  assert.equal(invalid.start_date, "2017-12-01");
  assert.equal(invalid.end_date, selection.end_date);
  assert.match(validateRange(invalid, bounds), /historical range/);
  assert.match(validateRange({ start_date: "2018-02-30", end_date: bounds.end }, bounds), /valid historical dates/);
  assert.match(validateRange(selection, undefined), /no valid historical date range/);
});

test("full-range reset restores both boundaries and removes short-history errors", () => {
  assert.match(validateRange(selection, bounds), /at least 30/);
  const reset = updateHistoricalRange(selection, { start_date: bounds.start, end_date: bounds.end }, bounds);
  assert.equal(validateRange(reset, bounds), null);
  assert.equal(historicalDayCount(reset, bounds), 90);
});

test("cleared optional dates still generate forecasts after the actual last observation", () => {
  const dataset = createSampleDataset();
  const config = { ...resolveHistoricalRange({ start_date: "", end_date: "" }, dataset.date_bounds), horizon_steps: "7", model: "best" };
  const result = createSampleForecast(dataset, config);
  assert.equal(result.history[0].date, dataset.date_bounds.start);
  assert.equal(result.history.at(-1).date, dataset.date_bounds.end);
  assert.ok(result.forecast[0].date > dataset.date_bounds.end);
  assert.equal(result.forecast.length, 7);
});
