"use client";

import { useEffect, useRef, useState } from "react";
import { ChartNoAxesCombined, CircleAlert, Download, LoaderCircle } from "lucide-react";
import Papa from "papaparse";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { SectionHeading } from "./section-heading";
import { ForecastChart } from "./forecast-chart";
import { downloadBlob, downloadForecast } from "@/lib/api";
import { formatDate } from "@/lib/dataset";
import { MODEL_LABELS } from "@/lib/forecast-options";

export function ForecastResult({ result, predicting, archived = false }) {
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState("");
  const activeResult = useRef(result);
  useEffect(() => {
    activeResult.current = result;
    return () => { activeResult.current = null; };
  }, [result]);

  async function handleExport() {
    setExporting(true);
    setExportError("");
    try {
      let blob;
      if (result.isSample || archived) {
        const csv = Papa.unparse(result.forecast.map((point) => ({ date: point.date, predicted_value: point.value, target: result.configuration?.target || "order_count", unit: result.unit || "orders", currency: result.currency || "", interval: result.interval, model: result.isSample ? "sample-illustration" : result.resolved_model, artifact_version: result.artifact_version || "", sample_preview: Boolean(result.isSample) })), { escapeFormulae: true });
        blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
      } else {
        blob = await downloadForecast(result.forecast_id);
      }
      if (activeResult.current === result) downloadBlob(blob, result.isSample ? "sample_forecast.csv" : "forecast.csv");
    } catch (error) {
      if (activeResult.current === result) setExportError(error.message);
    } finally { setExporting(false); }
  }

  const title = result?.configuration?.target === "revenue" ? "Predicted revenue" : result?.configuration?.target === "quantity" ? "Predicted quantity" : "Predicted orders";

  return (
    <section aria-label="Forecast result" aria-busy={predicting}>
      <Card className="gap-0 overflow-hidden py-5 shadow-xs sm:py-6">
        <SectionHeading number="03" title="Forecast result" description="Your historical data, with a view of what comes next.">
          {result && <Badge variant="outline" className="font-normal">{result.isSample ? "Sample preview" : "Forecast ready"}</Badge>}
        </SectionHeading>
        <CardContent className="px-5 pt-5 sm:px-6 sm:pt-6">
          {!result ? (
            <div className="flex min-h-[260px] flex-col items-center justify-center rounded-lg border bg-muted/15 px-5 py-10 text-center">
              <span className="mb-4 flex size-11 items-center justify-center rounded-lg border bg-card">
                {predicting ? <LoaderCircle className="size-5 animate-spin text-muted-foreground" /> : <ChartNoAxesCombined className="size-5 text-muted-foreground" />}
              </span>
              <h3 className="text-sm font-medium">{predicting ? "Preparing your forecast…" : "Your forecast will appear here"}</h3>
              <p className="mt-2 max-w-sm text-sm leading-relaxed text-muted-foreground">{predicting ? "Processing the selected history and forecast settings." : "Upload a dataset and select Predict to compare historical orders with future values."}</p>
              <span className="mt-5 flex flex-wrap justify-center gap-5 text-xs text-muted-foreground"><span className="flex items-center gap-2"><span className="h-0.5 w-4 bg-muted-foreground/50" />Historical data</span><span className="flex items-center gap-2"><span className="w-4 border-t-2 border-dashed border-chart-1/60" />Future forecast</span></span>
            </div>
          ) : (
            <div>
              {result.isSample && <Alert className="mb-6 border-chart-1/20 bg-chart-1/4"><CircleAlert className="size-4 text-chart-1" /><AlertDescription>Sample preview — no model connected. Values are illustrative and are not ANN, LSTM, or GRU predictions.</AlertDescription></Alert>}
              <div className="mb-7 flex flex-wrap items-start justify-between gap-4">
                <div><h3 className="text-lg font-semibold tracking-tight">{title}</h3><p className="mt-1 text-sm text-muted-foreground">Historical observations and {result.isSample ? "sample" : "predicted"} future values.</p></div>
                <Button variant="outline" size="sm" onClick={handleExport} disabled={exporting} className="gap-2">{exporting ? <LoaderCircle className="size-4 animate-spin" /> : <Download className="size-4" />}{result.isSample ? "Export Sample CSV" : "Export Forecast CSV"}</Button>
              </div>
              {exportError && <p role="alert" className="mb-4 text-sm text-destructive">{exportError}</p>}
              <ForecastChart result={result} />
              <dl className="mt-6 grid gap-x-8 gap-y-4 border-t pt-5 text-sm sm:grid-cols-3">
                <div><dt className="text-xs text-muted-foreground">Selected model</dt><dd className="mt-1.5 font-medium">{result.isSample ? "Sample illustration" : (MODEL_LABELS[result.resolved_model] || result.resolved_model)}{result.requested_model === "best" && !result.isSample && <span className="ml-2 text-xs font-normal text-muted-foreground">Recommended</span>}</dd></div>
                <div><dt className="text-xs text-muted-foreground">Forecast period</dt><dd className="mt-1.5 font-medium">{result.horizon_steps} {result.interval === "monthly" ? "months" : result.interval === "weekly" ? "weeks" : "days"}</dd></div>
                <div><dt className="text-xs text-muted-foreground">Forecast dates</dt><dd className="mt-1.5 font-medium">{formatDate(result.forecast_start, { year: undefined })} – {formatDate(result.forecast_end)}</dd></div>
              </dl>
              {!result.isSample && Number.isFinite(result.validation_metrics?.mae) && <p className="mt-4 text-xs text-muted-foreground">Stored validation MAE: {result.validation_metrics.mae.toLocaleString()} {result.unit}. This is a training evaluation score, not measured accuracy on this upload.</p>}
              {result.isSample && <p className="mt-4 text-xs text-muted-foreground">Selected preview option: {MODEL_LABELS[result.configuration.model]}. No model ranking or accuracy is implied.</p>}
              {result.warnings?.map((warning, index) => <p key={index} className="mt-3 text-sm text-muted-foreground">{warning}</p>)}
              <details className="mt-6 border-t pt-4">
                <summary className="w-fit cursor-pointer rounded-sm text-sm font-medium underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-ring">View forecast data</summary>
                <div className="mt-3 max-h-72 overflow-auto rounded-md border">
                  <Table><TableHeader><TableRow><TableHead>Date</TableHead><TableHead className="text-right">{result.isSample ? "Sample value" : "Predicted value"} ({result.currency || result.unit || "orders"})</TableHead></TableRow></TableHeader>
                    <TableBody>{result.forecast.map((point) => <TableRow key={point.date}><TableCell>{formatDate(point.date)}</TableCell><TableCell className="text-right font-mono tabular-nums">{point.value.toLocaleString("en-US", { maximumFractionDigits: 2 })}</TableCell></TableRow>)}</TableBody>
                  </Table>
                </div>
              </details>
            </div>
          )}
        </CardContent>
      </Card>
    </section>
  );
}
