"use client";

import { Button } from "@/components/ui/button";
import { DateField } from "./date-field";
import { formatDate, historicalDayCount, parseDate } from "@/lib/dataset";

export function HistoricalData({ dataset, config, busy, onChange, rangeError, minimumHistory }) {
  const start = parseDate(dataset?.date_bounds?.start) || "";
  const end = parseDate(dataset?.date_bounds?.end) || "";
  const bounds = { start, end };
  const ready = Boolean(dataset && !dataset.requires_mapping && start && end && start <= end);
  const days = ready ? historicalDayCount(config, bounds) : null;
  const scopes = [
    ["category", "all categories"], ["product_id", "all products"], ["region", "all regions"],
  ].filter(([field]) => dataset?.mapping?.[field] || dataset?.columns?.includes(field)).map(([, label]) => label);

  return (
    <fieldset className="min-w-0" aria-describedby="date-range-help">
      <legend className="mb-3 w-full text-sm font-medium">Historical data <span className="ml-1 font-normal text-muted-foreground">(optional)</span></legend>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground">{ready ? `Available: ${formatDate(start)} – ${formatDate(end)}` : dataset?.requires_mapping ? "Confirm your column mapping to enable historical dates." : "Upload a CSV or use the sample dataset to enable historical dates."}</p>
        <Button type="button" variant="link" size="sm" className="h-auto p-0 text-xs text-muted-foreground" disabled={!ready || busy} onClick={() => onChange({ start_date: start, end_date: end })}>Use full date range</Button>
      </div>
      {ready && scopes.length > 0 && <div className="mb-5 rounded-md border bg-muted/20 px-3 py-2.5">
        <p className="text-sm">Dataset scope: {scopes.join(" · ")}.</p>
        <p className="mt-1 text-xs leading-relaxed text-muted-foreground">Category, product, and region filtering requires a compatible subset model. The current forecast uses the full dataset scope.</p>
      </div>}
      <div className="grid gap-x-6 gap-y-5 sm:grid-cols-2">
        <DateField id="start-date" label="Start date" value={config.start_date} min={start || undefined} max={end || undefined} fallback={start || undefined} disabled={!ready || busy} invalid={Boolean(rangeError)} onChange={(value) => onChange({ start_date: value })} />
        <DateField id="end-date" label="End date" value={config.end_date} min={start || undefined} max={end || undefined} fallback={end || undefined} disabled={!ready || busy} invalid={Boolean(rangeError)} onChange={(value) => onChange({ end_date: value })} />
      </div>
      <p id="date-range-help" className="mt-3 text-xs leading-relaxed text-muted-foreground">Dates select past observations. Leave a date blank to use the dataset boundary. Your forecast starts after the last selected complete day.</p>
      {ready && <p className="mt-2 text-xs text-muted-foreground">{days !== null && days > 0 ? `${days} historical days selected · ` : ""}At least {minimumHistory} days required. Crossing a selected date adjusts the other endpoint.</p>}
      {rangeError && <p id="date-range-error" role="alert" className="mt-3 text-sm text-destructive">{rangeError}</p>}
    </fieldset>
  );
}
