export const HISTORY_KEY = "forecast.history.v1";
export const MAX_HISTORY_ENTRIES = 50;
const EMPTY = { entries: [], error: null, ready: false };

function datasetSummary(dataset) {
  return {
    filename: dataset.filename,
    row_count: dataset.row_count,
    date_bounds: dataset.date_bounds || null,
    isSample: Boolean(dataset.isSample),
  };
}

function isValidEntry(entry) {
  return entry && typeof entry.id === "string" && typeof entry.createdAt === "string"
    && Number.isFinite(Date.parse(entry.createdAt)) && typeof entry.saved === "boolean"
    && typeof entry.dataset?.filename === "string" && Number.isFinite(entry.dataset.row_count)
    && (entry.result === null || (Array.isArray(entry.result?.history) && Array.isArray(entry.result?.forecast)
      && entry.result.forecast.length > 0 && [...entry.result.history, ...entry.result.forecast]
        .every((point) => typeof point.date === "string" && /^\d{4}-\d{2}-\d{2}$/.test(point.date) && Number.isFinite(point.value))));
}

function newestFirst(entries) {
  return [...entries].sort((a, b) => (b.completedAt || b.createdAt).localeCompare(a.completedAt || a.createdAt));
}

export function sortHistory(entries, savedOnly = false) {
  return newestFirst(entries.filter((entry) => !savedOnly || entry.saved))
    .sort((a, b) => Number(b.saved) - Number(a.saved));
}

function retainHistory(entries) {
  const retained = newestFirst(entries);
  while (retained.length > MAX_HISTORY_ENTRIES) {
    const index = retained.findLastIndex((entry) => !entry.saved);
    if (index < 0 || index === 0) throw new Error("History is full of saved forecasts. Unsave an older entry to make room.");
    retained.splice(index, 1);
  }
  return retained;
}

export function createHistoryStore({ getStorage, now = () => new Date().toISOString(), makeId = () => crypto.randomUUID() }) {
  let snapshot = EMPTY;
  let lastRaw;
  let unreadable = false;
  const listeners = new Set();
  const notify = () => listeners.forEach((listener) => listener());
  function fail(message) {
    snapshot = { ...snapshot, ready: true, error: message };
    notify();
    return { id: null, error: message };
  }
  function getSnapshot() {
    try {
      const raw = getStorage().getItem(HISTORY_KEY);
      if (raw === lastRaw && snapshot.ready) return snapshot;
      lastRaw = raw;
      const data = raw ? JSON.parse(raw) : { version: 1, entries: [] };
      if (data.version !== 1 || !Array.isArray(data.entries) || !data.entries.every(isValidEntry)) throw new Error("Invalid history");
      unreadable = false;
      snapshot = { entries: data.entries, ready: true, error: null };
    } catch {
      unreadable = true;
      if (!snapshot.ready || snapshot.error !== "Browser history is unavailable or could not be read. Existing storage has not been changed.") {
        snapshot = { ...snapshot, ready: true, error: "Browser history is unavailable or could not be read. Existing storage has not been changed." };
      }
    }
    return snapshot;
  }
  function commit(entries, id) {
    if (unreadable) return fail("Browser history could not be read. This forecast cannot be stored locally.");
    try {
      const retained = retainHistory(entries);
      const raw = JSON.stringify({ version: 1, entries: retained });
      if (new Blob([raw]).size > 2 * 1024 * 1024) return fail("Browser history is full. This forecast could not be stored.");
      getStorage().setItem(HISTORY_KEY, raw);
      lastRaw = raw;
      snapshot = { entries: retained, ready: true, error: null };
      notify();
      return { id, error: null };
    } catch (error) {
      return fail(error.message.startsWith("History is full") ? error.message : "Changes could not be saved in this browser. Check available storage and try again.");
    }
  }
  return {
    getSnapshot,
    getServerSnapshot: () => EMPTY,
    subscribe(listener) { listeners.add(listener); return () => listeners.delete(listener); },
    refresh() { lastRaw = undefined; notify(); },
    addDataset(dataset) {
      const current = getSnapshot();
      const id = makeId();
      return commit([{ id, createdAt: now(), completedAt: null, saved: false, dataset: datasetSummary(dataset), configuration: null, result: null }, ...current.entries], id);
    },
    recordForecast(datasetId, dataset, config, result) {
      const current = getSnapshot();
      const pending = current.entries.find((entry) => entry.id === datasetId && !entry.result);
      const id = pending?.id || makeId();
      const timestamp = now();
      // Keep the chart's visible context, never the uploaded raw CSV.
      const storedResult = {
        isSample: Boolean(result.isSample), history: result.history.slice(-60), history_truncated: result.history.length > 60, forecast: result.forecast,
        configuration: { ...config, ...result.configuration }, requested_model: result.requested_model || config.model,
        resolved_model: result.resolved_model, forecast_id: result.forecast_id,
        forecast_start: result.forecast_start, forecast_end: result.forecast_end,
        horizon_steps: result.horizon_steps, interval: result.interval, unit: result.unit,
        currency: result.currency, artifact_version: result.artifact_version,
        warnings: result.warnings || [], validation_metrics: result.validation_metrics,
      };
      const entry = {
        id, createdAt: pending?.createdAt || timestamp, completedAt: timestamp,
        saved: pending?.saved || false, dataset: datasetSummary(dataset),
        configuration: storedResult.configuration, result: storedResult,
      };
      return commit([entry, ...current.entries.filter((item) => item.id !== id)], id);
    },
    toggleSaved(id) {
      const current = getSnapshot();
      if (!current.entries.some((entry) => entry.id === id)) return fail("This history entry is no longer available.");
      return commit(current.entries.map((entry) => entry.id === id ? { ...entry, saved: !entry.saved } : entry), id);
    },
  };
}

export const forecastHistory = createHistoryStore({ getStorage: () => window.localStorage });
