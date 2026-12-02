"use client";

import Link from "next/link";
import { FileSpreadsheet, Heart, History, CircleAlert } from "lucide-react";
import { useForecastHistory } from "@/hooks/use-forecast-history";
import { forecastHistory, sortHistory } from "@/lib/forecast-history";
import { formatDate } from "@/lib/dataset";
import { MODEL_LABELS } from "@/lib/forecast-options";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { ForecastResult } from "@/components/forecast/forecast-result";

function timestamp(value) {
  return new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }).format(new Date(value));
}

function predictedTotal(result) {
  const total = result.forecast.reduce((sum, point) => sum + point.value, 0);
  return new Intl.NumberFormat("en-US", result.currency
    ? { style: "currency", currency: result.currency, maximumFractionDigits: 2 }
    : { maximumFractionDigits: 1 }).format(total);
}

export function HistoryList({ savedOnly = false }) {
  const { entries, ready, error } = useForecastHistory();
  const visible = sortHistory(entries, savedOnly);
  const EmptyIcon = savedOnly ? Heart : History;

  return (
    <div>
      <p className="mb-6 text-sm leading-relaxed text-muted-foreground">Stored in this browser. Raw CSV files are not retained.{!savedOnly && " Saved entries appear first."}</p>
      {error && <Alert variant="destructive" className="mb-5"><CircleAlert className="size-4" /><AlertDescription>{error}</AlertDescription></Alert>}
      {!ready ? <p role="status" className="py-16 text-center text-sm text-muted-foreground">Loading your history…</p> : !visible.length ? (
        <Card className="shadow-xs"><CardContent className="flex flex-col items-center px-5 py-14 text-center">
          <span className="mb-4 flex size-11 items-center justify-center rounded-lg border bg-muted/30"><EmptyIcon className="size-5 text-muted-foreground" /></span>
          <h2 className="text-base font-medium">{savedOnly ? "No saved forecasts yet" : "Your history starts here"}</h2>
          <p className="mt-2 max-w-sm text-sm leading-relaxed text-muted-foreground">{savedOnly ? "Select the heart on any history entry to keep it here for quick access." : "Upload a dataset or try the sample. Your dataset and completed predictions will appear here."}</p>
          <Button asChild variant="outline" className="mt-6"><Link href={savedOnly ? "/history" : "/"}>{savedOnly ? "View history" : "Create a forecast"}</Link></Button>
        </CardContent></Card>
      ) : <div className="space-y-4">
        <p role="status" className="text-sm text-muted-foreground">{visible.length} {savedOnly ? "saved " : ""}{visible.length === 1 ? "entry" : "entries"}</p>
        {visible.map((entry) => <Card key={entry.id} className="gap-0 py-0 shadow-xs">
          <CardContent className="p-5 sm:p-6">
            <div className="flex items-start gap-3">
              <span className="mt-0.5 flex size-10 shrink-0 items-center justify-center rounded-md border bg-muted/30"><FileSpreadsheet className="size-5 text-muted-foreground" /></span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="break-all text-sm font-semibold">{entry.dataset.filename}</h2>
                  {entry.dataset.isSample && <Badge variant="secondary" className="font-normal">Sample</Badge>}
                  {entry.saved && <Badge variant="outline" className="font-normal">Saved</Badge>}
                </div>
                <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{timestamp(entry.completedAt || entry.createdAt)} · {entry.dataset.row_count.toLocaleString()} rows</p>
              </div>
              <Button variant="ghost" size="icon" className={entry.saved ? "shrink-0 text-rose-600 hover:text-rose-600 dark:text-rose-400" : "shrink-0 text-muted-foreground"}
                onClick={() => forecastHistory.toggleSaved(entry.id)} aria-pressed={entry.saved}
                aria-label={`${entry.saved ? "Unsave" : "Save"} ${entry.dataset.filename}`} title={entry.saved ? "Remove from Saved" : "Save this entry"}>
                <Heart className={`size-5 ${entry.saved ? "fill-current" : ""}`} />
              </Button>
            </div>
            {entry.result ? <>
              <dl className="mt-5 grid gap-4 rounded-lg border bg-muted/20 p-4 text-sm sm:grid-cols-3">
                <div><dt className="text-xs text-muted-foreground">{entry.result.isSample ? "Sample total" : "Predicted total"}</dt><dd className="mt-1 font-medium tabular-nums">{predictedTotal(entry.result)} {!entry.result.currency && (entry.result.unit || "orders")}</dd></div>
                <div><dt className="text-xs text-muted-foreground">Model</dt><dd className="mt-1 font-medium">{entry.result.isSample ? "Sample illustration" : (MODEL_LABELS[entry.result.resolved_model] || entry.result.resolved_model)}</dd></div>
                <div><dt className="text-xs text-muted-foreground">Forecast period</dt><dd className="mt-1 font-medium">{entry.result.horizon_steps} {entry.result.interval === "monthly" ? "months" : entry.result.interval === "weekly" ? "weeks" : "days"}</dd></div>
              </dl>
              <details className="mt-4">
                <summary className="w-fit cursor-pointer rounded-sm text-sm font-medium underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-ring">View forecast and settings</summary>
                <div className="mt-4 space-y-4">
                  <p className="text-sm leading-relaxed text-muted-foreground">Historical range: {formatDate(entry.configuration.start_date)} – {formatDate(entry.configuration.end_date)}. Target: {entry.configuration.target?.replaceAll("_", " ")}. Selected model: {MODEL_LABELS[entry.configuration.model] || entry.configuration.model}.</p>
                  <ForecastResult result={entry.result} archived />
                </div>
              </details>
            </> : <p className="mt-5 rounded-lg border bg-muted/20 px-4 py-3 text-sm text-muted-foreground">Dataset uploaded · No prediction yet{entry.dataset.date_bounds && <span className="mt-1 block text-xs">Observed history: {formatDate(entry.dataset.date_bounds.start)} – {formatDate(entry.dataset.date_bounds.end)}</span>}</p>}
          </CardContent>
        </Card>)}
      </div>}
    </div>
  );
}
