export const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/$/, "");

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...options, cache: "no-store" });
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Error("Cannot reach the forecasting service. Check the connection and try again.");
  }
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new Error(data?.error?.message || (response.status === 410 ? "This dataset has expired. Upload it again." : `The request failed (${response.status}). Please try again.`));
  }
  return response;
}

export async function uploadDataset(file, signal) {
  const body = new FormData();
  body.append("file", file);
  return (await request("/datasets", { method: "POST", body, signal })).json();
}

export async function mapDataset(id, mapping, signal) {
  return (await request(`/datasets/${encodeURIComponent(id)}/mapping`, {
    method: "PATCH", signal, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ mapping }),
  })).json();
}

export async function getOptions(id, signal) {
  return (await request(`/datasets/${encodeURIComponent(id)}/options`, { signal })).json();
}

export async function predictDataset(dataset, config, signal) {
  return (await request("/forecasts", {
    method: "POST", signal, headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      dataset_id: dataset.dataset_id, target: config.target, interval: config.interval,
      model: config.model, horizon_steps: Number(config.horizon_steps),
      filters: { start_date: config.start_date, end_date: config.end_date, category: null, product_id: null, region: null },
    }),
  })).json();
}

export async function downloadForecast(id, signal) {
  return (await request(`/forecasts/${encodeURIComponent(id)}/export`, { signal })).blob();
}

export function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
