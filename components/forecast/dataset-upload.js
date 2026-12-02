"use client";

import { useRef, useState } from "react";
import { Check, CircleAlert, FileSpreadsheet, LoaderCircle, Upload, X } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { SectionHeading } from "./section-heading";
import { formatDate } from "@/lib/dataset";
import { cn } from "@/lib/utils";

export function DatasetUpload({ dataset, busy, error, onUpload, onSample, onRemove, children, connected }) {
  const input = useRef(null);
  const [dragging, setDragging] = useState(false);
  const previewColumns = (dataset?.columns || []).slice(0, 5);

  return (
    <section aria-label="Dataset upload">
      <Card className="gap-0 overflow-hidden py-5 shadow-xs sm:py-6">
        <SectionHeading number="01" title="Dataset upload" description="Start with your e-commerce order history.">
          {dataset && !dataset.requires_mapping && <Badge variant="outline" className="gap-1.5 font-normal"><Check className="size-3" />{dataset.isSample ? "Sample loaded" : "CSV loaded"}</Badge>}
        </SectionHeading>
        <CardContent className="px-5 pt-5 sm:px-6 sm:pt-6">
          <Input
            ref={input} id="dataset-file" type="file" accept=".csv,text/csv" className="sr-only" tabIndex={-1}
            disabled={busy} aria-label="Upload CSV dataset"
            onChange={(event) => { const file = event.target.files?.[0]; if (file) onUpload(file); event.target.value = ""; }}
          />
          {!dataset ? (
            <button
              type="button" disabled={busy}
              className={cn("flex min-h-48 w-full flex-col items-center justify-center rounded-lg border border-dashed border-input bg-muted/20 px-5 py-8 text-center transition-colors hover:border-muted-foreground/50 hover:bg-muted/45 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring disabled:cursor-wait disabled:opacity-70", dragging && "border-primary bg-muted")}
              onClick={() => input.current?.click()}
              onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
              onDragLeave={() => setDragging(false)}
              onDrop={(event) => { event.preventDefault(); setDragging(false); const file = event.dataTransfer.files?.[0]; if (file && !busy) onUpload(file); }}
            >
              <span className="mb-4 flex size-11 items-center justify-center rounded-lg border bg-card shadow-xs">
                {busy ? <LoaderCircle className="size-5 animate-spin text-muted-foreground" /> : <Upload className="size-5 text-muted-foreground" />}
              </span>
              <span className="text-sm font-medium">{busy ? "Reading your dataset…" : "Click to upload or drag and drop"}</span>
              <span className="mt-1.5 text-sm text-muted-foreground">CSV files only · Up to 20 MiB</span>
            </button>
          ) : (
            <div>
              <div className="flex items-center gap-3 rounded-lg border bg-muted/20 px-4 py-3.5">
                <span className="flex size-10 shrink-0 items-center justify-center rounded-md border bg-card"><FileSpreadsheet className="size-5 text-muted-foreground" /></span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{dataset.filename}</p>
                  <p className="mt-0.5 text-xs leading-relaxed text-muted-foreground">{dataset.row_count?.toLocaleString()} rows · {dataset.columns?.length} columns{dataset.date_bounds?.start && ` · ${formatDate(dataset.date_bounds.start)} – ${formatDate(dataset.date_bounds.end)}`}</p>
                </div>
                <Button variant="ghost" size="icon" disabled={busy} onClick={onRemove} aria-label="Remove dataset" title="Remove dataset"><X className="size-4" /></Button>
              </div>
              {dataset.preview?.length > 0 && (
                <details className="group mt-4">
                  <summary className="w-fit cursor-pointer rounded-sm text-sm text-muted-foreground underline-offset-4 hover:text-foreground hover:underline focus-visible:outline-2 focus-visible:outline-ring">Preview dataset <span className="ml-1 text-xs">(first {dataset.preview.length} rows)</span></summary>
                  <div className="mt-3 overflow-hidden rounded-md border">
                    <Table>
                      <TableHeader><TableRow>{previewColumns.map((column) => <TableHead key={column} className="h-10 bg-muted/30 font-mono text-xs">{column}</TableHead>)}</TableRow></TableHeader>
                      <TableBody>{dataset.preview.map((row, index) => <TableRow key={index}>{previewColumns.map((column) => <TableCell key={column} className="max-w-48 truncate text-xs">{String(row[column] ?? "—")}</TableCell>)}</TableRow>)}</TableBody>
                    </Table>
                  </div>
                </details>
              )}
              {children}
              {dataset.warnings?.map((warning, index) => <p key={index} className="mt-3 text-sm text-muted-foreground">{warning}</p>)}
            </div>
          )}
          {error && <Alert variant="destructive" className="mt-4"><CircleAlert className="size-4" /><AlertDescription>{error}</AlertDescription></Alert>}
          <div className="mt-4 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 text-sm">
            <p className="text-muted-foreground">{connected ? "Columns are detected automatically after upload." : "Preview mode · Files stay in your browser."}</p>
            <Button variant="link" size="sm" className="h-auto px-0 py-1 text-sm" disabled={busy} onClick={onSample}>Use sample dataset</Button>
          </div>
          {!connected && dataset && !dataset.isSample && !dataset.requires_mapping && <p className="mt-2 text-sm text-muted-foreground">CSV inspection only. A connected forecasting service is required to predict from this file.</p>}
        </CardContent>
      </Card>
    </section>
  );
}
