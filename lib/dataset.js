import Papa from "papaparse";

export const MAX_FILE_SIZE = 20 * 1024 * 1024;
export const REQUIRED_FIELDS = ["date", "order_id", "order_item_id"];
export const FIELD_LABELS = { date: "Purchase date", order_id: "Order ID", order_item_id: "Order item ID" };

const ALIASES = {
  date: ["date", "purchase_date", "order_date", "order_purchase_timestamp"],
  order_id: ["order_id", "order_number"],
  order_item_id: ["order_item_id", "item_id"],
  quantity: ["quantity", "qty"],
  revenue: ["revenue", "price", "item_revenue"],
  category: ["category", "product_category_name"],
  product_id: ["product_id"],
  region: ["region", "customer_state", "state"],
  currency: ["currency"],
};

export function parseDate(value) {
  const text = String(value ?? "").trim();
  const match = /^(\d{4}-\d{2}-\d{2})(?:[ T](?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?(?:Z|[+-](?:[01]\d|2[0-3]):?[0-5]\d)?)?$/.exec(text);
  if (!match) return null;
  const parsed = new Date(`${match[1]}T00:00:00Z`);
  return Number.isFinite(parsed.getTime()) && parsed.toISOString().slice(0, 10) === match[1] ? match[1] : null;
}

export function addDays(date, days) {
  const value = new Date(`${date}T00:00:00Z`);
  value.setUTCDate(value.getUTCDate() + days);
  return value.toISOString().slice(0, 10);
}

export function formatDate(value, options = {}) {
  if (!value) return "—";
  return new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC", ...options }).format(new Date(`${value}T00:00:00Z`));
}

export function detectMapping(columns) {
  return Object.fromEntries(Object.entries(ALIASES).map(([field, aliases]) => {
    const exact = columns.find((column) => column.toLowerCase() === field);
    const candidates = columns.filter((column) => aliases.includes(column.toLowerCase()));
    return [field, exact || (candidates.length === 1 ? candidates[0] : "")];
  }));
}

export function inspectRecords(records, columns, mapping) {
  if (REQUIRED_FIELDS.some((field) => !mapping[field])) throw new Error("Map the purchase date, order ID, and order item ID before continuing.");
  const keys = new Set();
  const currencies = new Set();
  let start = null;
  let end = null;
  records.forEach((row, index) => {
    const date = parseDate(row[mapping.date]);
    if (!date) throw new Error(`Row ${index + 2}: use a valid ISO date (YYYY-MM-DD) or ISO timestamp.`);
    const order = String(row[mapping.order_id] ?? "").trim();
    const item = String(row[mapping.order_item_id] ?? "").trim();
    if (!order || !item) throw new Error(`Row ${index + 2}: order ID and order item ID are required.`);
    const key = JSON.stringify([order, item]);
    if (keys.has(key)) throw new Error(`Row ${index + 2}: duplicate order/item key. Remove duplicate items before uploading.`);
    keys.add(key);
    for (const field of ["quantity", "revenue"]) {
      if (mapping[field]) {
        const raw = String(row[mapping[field]] ?? "").trim();
        if (!raw || !Number.isFinite(Number(raw)) || Number(raw) < 0) throw new Error(`Row ${index + 2}: ${field} must be a non-negative number.`);
      }
    }
    if (mapping.currency) currencies.add(String(row[mapping.currency] ?? "").trim());
    if (!start || date < start) start = date;
    if (!end || date > end) end = date;
  });
  if (currencies.size > 1 || (mapping.currency && currencies.has(""))) throw new Error("Use one consistent, non-empty currency code throughout the CSV.");
  const knownColumns = new Set(Object.values(mapping).filter(Boolean));
  const unknown = columns.filter((column) => !knownColumns.has(column));
  return {
    columns, mapping, records, row_count: records.length,
    preview: records.slice(0, 5), date_bounds: { start, end }, requires_mapping: false,
    warnings: unknown.length ? [`Unmapped columns are excluded from the preview: ${unknown.join(", ")}.`] : [],
  };
}

export async function readLocalCsv(file) {
  if (!file.name.toLowerCase().endsWith(".csv")) throw new Error("Choose a .csv file.");
  if (!file.size) throw new Error("This CSV is empty. Choose a file with a header and data rows.");
  if (file.size > MAX_FILE_SIZE) throw new Error("The file exceeds 20 MiB. Choose a smaller CSV.");
  const parsed = Papa.parse(await file.text(), { header: true, skipEmptyLines: "greedy", transformHeader: (header) => header.replace(/^\uFEFF/, "").trim() });
  if (parsed.errors.length) throw new Error(`CSV could not be read: ${parsed.errors[0].message}`);
  if (parsed.meta.renamedHeaders && Object.keys(parsed.meta.renamedHeaders).length) throw new Error("Duplicate column names found. Give each column a unique name.");
  if (!parsed.data.length) throw new Error("Add at least one data row beneath the CSV header.");
  if (parsed.data.length > 250000) throw new Error("Local preview supports at most 250,000 rows. Use a smaller CSV.");
  const columns = parsed.meta.fields;
  const mapping = detectMapping(columns);
  if (REQUIRED_FIELDS.some((field) => !mapping[field])) {
    return { columns, mapping, records: parsed.data, row_count: parsed.data.length, preview: parsed.data.slice(0, 5), warnings: [], requires_mapping: true };
  }
  return inspectRecords(parsed.data, columns, mapping);
}

export function aggregateOrderCount(records, mapping, start, end) {
  const orders = new Map();
  for (const row of records) {
    const date = parseDate(row[mapping.date]);
    if (date < start || date > end) continue;
    if (!orders.has(date)) orders.set(date, new Set());
    orders.get(date).add(String(row[mapping.order_id]).trim());
  }
  const points = [];
  for (let date = start; date <= end; date = addDays(date, 1)) points.push({ date, value: orders.get(date)?.size || 0 });
  return points;
}

export function resolveHistoricalRange(config, bounds = {}) {
  return { start_date: config.start_date || bounds?.start || "", end_date: config.end_date || bounds?.end || "" };
}

export function historicalDayCount(config, bounds) {
  const { start_date, end_date } = resolveHistoricalRange(config, bounds);
  if (!parseDate(start_date) || !parseDate(end_date)) return null;
  return Math.round((new Date(`${end_date}T00:00:00Z`) - new Date(`${start_date}T00:00:00Z`)) / 86400000) + 1;
}

export function updateHistoricalRange(current, patch, bounds) {
  const next = { ...current, ...patch };
  const { start_date, end_date } = resolveHistoricalRange(next, bounds);
  const inBounds = (value) => parseDate(value) && bounds?.start && bounds?.end && value >= bounds.start && value <= bounds.end;
  if (inBounds(start_date) && inBounds(end_date) && start_date > end_date) {
    if ("start_date" in patch && !("end_date" in patch)) next.end_date = start_date;
    else if ("end_date" in patch && !("start_date" in patch)) next.start_date = end_date;
  }
  return next;
}

export function validateRange(config, bounds, minimum = 30) {
  if (!parseDate(bounds?.start) || !parseDate(bounds?.end) || bounds.start > bounds.end) return "The dataset has no valid historical date range. Upload a valid dataset.";
  const { start_date, end_date } = resolveHistoricalRange(config, bounds);
  if (!parseDate(start_date) || !parseDate(end_date)) return "Enter valid historical dates.";
  if (start_date > end_date) return "Start date must be on or before end date.";
  if (start_date < bounds.start || end_date > bounds.end) return "Choose dates within the dataset's historical range.";
  const length = historicalDayCount(config, bounds);
  if (length < minimum) return `Select at least ${minimum} complete days of history. This range has ${length}.`;
  return null;
}
