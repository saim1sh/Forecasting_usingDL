import { test } from "node:test";
import assert from "node:assert/strict";
import { createHistoryStore, HISTORY_KEY, MAX_HISTORY_ENTRIES, sortHistory } from "../lib/forecast-history.js";

function setup() {
  const values = new Map();
  let index = 0;
  let tick = 0;
  const storage = { getItem: (key) => values.get(key) || null, setItem: (key, value) => values.set(key, value) };
  const options = { getStorage: () => storage, makeId: () => `id-${++index}`, now: () => new Date(1700000000000 + tick++ * 1000).toISOString() };
  return { store: createHistoryStore(options), storage, values, options };
}
const dataset = { filename: "orders.csv", row_count: 100, date_bounds: { start: "2018-01-01", end: "2018-03-31" }, records: [{ private: "must not persist" }] };
const config = { target: "order_count", start_date: "2018-01-01", end_date: "2018-03-31", model: "ann", horizon_steps: "7" };
const result = {
  history: Array.from({ length: 90 }, (_, index) => ({ date: `2018-01-${String(index % 28 + 1).padStart(2, "0")}`, value: index })),
  forecast: [{ date: "2018-04-01", value: 42 }], forecast_start: "2018-04-01", forecast_end: "2018-04-01",
  horizon_steps: 1, interval: "daily", unit: "orders", resolved_model: "ann",
};

test("records validated uploads without retaining raw CSV rows", () => {
  const { store, values } = setup();
  store.addDataset(dataset);
  const entry = store.getSnapshot().entries[0];
  assert.equal(entry.dataset.filename, "orders.csv");
  assert.equal(entry.result, null);
  assert.ok(!values.get(HISTORY_KEY).includes("must not persist"));
});

test("first prediction completes its upload; later predictions retain separate snapshots", () => {
  const { store } = setup();
  const upload = store.addDataset(dataset);
  store.toggleSaved(upload.id);
  store.recordForecast(upload.id, dataset, config, result);
  assert.equal(store.getSnapshot().entries.length, 1);
  assert.equal(store.getSnapshot().entries[0].saved, true);
  assert.equal(store.getSnapshot().entries[0].result.history.length, 60);
  store.recordForecast(upload.id, dataset, { ...config, model: "lstm" }, { ...result, resolved_model: "lstm" });
  assert.equal(store.getSnapshot().entries.length, 2);
  assert.equal(store.getSnapshot().entries[0].result.resolved_model, "lstm");
  assert.equal(store.getSnapshot().entries[1].result.resolved_model, "ann");
});

test("saved state survives reload, filters Saved, and puts favorites first", () => {
  const { store, options } = setup();
  const first = store.addDataset(dataset);
  store.addDataset({ ...dataset, filename: "newer.csv" });
  store.toggleSaved(first.id);
  const reloaded = createHistoryStore(options);
  assert.equal(sortHistory(reloaded.getSnapshot().entries)[0].id, first.id);
  assert.equal(sortHistory(reloaded.getSnapshot().entries, true).length, 1);
  reloaded.toggleSaved(first.id);
  assert.equal(sortHistory(reloaded.getSnapshot().entries, true).length, 0);
});

test("retention evicts older unsaved entries and preserves saved ones", () => {
  const { store } = setup();
  const first = store.addDataset(dataset);
  store.toggleSaved(first.id);
  for (let i = 0; i < MAX_HISTORY_ENTRIES + 2; i++) store.addDataset(dataset);
  assert.equal(store.getSnapshot().entries.length, MAX_HISTORY_ENTRIES);
  assert.ok(store.getSnapshot().entries.some((entry) => entry.id === first.id));
});

test("full saved history rejects new entries without losing favorites", () => {
  const { store } = setup();
  for (let i = 0; i < MAX_HISTORY_ENTRIES; i++) {
    const entry = store.addDataset(dataset);
    store.toggleSaved(entry.id);
  }
  assert.match(store.addDataset(dataset).error, /Unsave/);
  assert.equal(store.getSnapshot().entries.length, MAX_HISTORY_ENTRIES);
  assert.ok(store.getSnapshot().entries.every((entry) => entry.saved));
});

test("corrupt history and storage write failures do not destroy existing data", () => {
  const { store, values, storage } = setup();
  store.addDataset(dataset);
  const old = values.get(HISTORY_KEY);
  storage.setItem = () => { throw new Error("quota exceeded"); };
  assert.ok(store.toggleSaved(store.getSnapshot().entries[0].id).error);
  assert.equal(values.get(HISTORY_KEY), old);
  assert.equal(store.getSnapshot().entries[0].saved, false);
  values.set(HISTORY_KEY, "corrupt");
  assert.ok(store.getSnapshot().error);
  store.addDataset(dataset);
  assert.equal(values.get(HISTORY_KEY), "corrupt");
});
