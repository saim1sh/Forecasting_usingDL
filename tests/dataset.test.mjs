import { test } from "node:test";
import assert from "node:assert/strict";
import { addDays, aggregateOrderCount, detectMapping, inspectRecords, parseDate, readLocalCsv, validateRange } from "../lib/dataset.js";
import { createSampleDataset, createSampleForecast } from "../lib/sample-data.js";

const mapping = { date: "date", order_id: "order_id", order_item_id: "order_item_id" };
const columns = Object.keys(mapping);
const row = (date, order, item) => ({ date, order_id: order, order_item_id: item });
const file = (content) => ({ name: "orders.csv", size: Buffer.byteLength(content), text: async () => content });

test("rejects impossible dates and ambiguous locale formats", () => {
  assert.equal(parseDate("2026-02-30"), null);
  assert.equal(parseDate("01/02/2026"), null);
  assert.equal(parseDate("2026-01-01T99:99:00"), null);
  assert.equal(parseDate("2024-02-29 12:30:00"), "2024-02-29");
  assert.equal(addDays("2024-02-29", 1), "2024-03-01");
});

test("counts an order once despite multiple items and fills calendar gaps", () => {
  const records = [row("2026-01-01", "a", "1"), row("2026-01-01", "a", "2"), row("2026-01-03", "b", "1")];
  assert.deepEqual(aggregateOrderCount(records, mapping, "2026-01-01", "2026-01-03"), [
    { date: "2026-01-01", value: 1 }, { date: "2026-01-02", value: 0 }, { date: "2026-01-03", value: 1 },
  ]);
});

test("does not accept duplicate item keys or negative revenue", () => {
  const records = [row("2026-01-01", "a", "1"), row("2026-01-01", "a", "1")];
  assert.throws(() => inspectRecords(records, columns, mapping), /duplicate order\/item key/);
  assert.throws(() => inspectRecords([{ ...records[0], revenue: "-4" }], [...columns, "revenue"], { ...mapping, revenue: "revenue" }), /non-negative/);
});

test("keeps ambiguous date aliases unmapped", () => {
  assert.equal(detectMapping(["purchase_date", "order_date", "order_id", "order_item_id"]).date, "");
});

test("parses quoted CSV fields and rejects malformed or repeated headers", async () => {
  const csv = 'date,order_id,order_item_id,category\n2026-01-01,a,1,"Home, living"\n';
  const data = await readLocalCsv(file(csv));
  assert.equal(data.records[0].category, "Home, living");
  await assert.rejects(readLocalCsv(file('date,date,order_id,order_item_id\n2026-01-01,2026-01-01,a,1')), /Duplicate column/);
  await assert.rejects(readLocalCsv(file('date,order_id,order_item_id\n2026-01-01,a')), /CSV could not/);
});

test("returns a mapping state for unrecognized required columns", async () => {
  const data = await readLocalCsv(file('purchased,order,item\n2026-01-01,a,1'));
  assert.equal(data.requires_mapping, true);
});

test("validates historical bounds and minimum history", () => {
  const bounds = { start: "2026-01-01", end: "2026-03-31" };
  assert.match(validateRange({ start_date: "2026-01-01", end_date: "2026-01-07" }, bounds), /at least 30/);
  assert.match(validateRange({ start_date: "2026-01-01", end_date: "2026-04-01" }, bounds), /historical range/);
  assert.equal(validateRange({ start_date: "2026-01-01", end_date: "2026-01-30" }, bounds), null);
});

test("sample horizons begin after the selected history and never claim a trained model", () => {
  const dataset = createSampleDataset();
  const result = createSampleForecast(dataset, { start_date: dataset.date_bounds.start, end_date: dataset.date_bounds.end, horizon_steps: "14", model: "lstm" });
  assert.equal(result.forecast.length, 14);
  assert.equal(result.forecast[0].date, addDays(dataset.date_bounds.end, 1));
  assert.equal(result.forecast.at(-1).date, addDays(dataset.date_bounds.end, 14));
  assert.equal(result.isSample, true);
  assert.equal(result.resolved_model, null);
});
