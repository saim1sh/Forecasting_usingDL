"use client";

import { useEffect, useRef, useState } from "react";
import { CircleAlert } from "lucide-react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { forecastHistory } from "@/lib/forecast-history";
import { useForecastHistory } from "@/hooks/use-forecast-history";
import { DatasetUpload } from "./dataset-upload";
import { ColumnMapping } from "./column-mapping";
import { ForecastConfig } from "./forecast-config";
import { ForecastResult } from "./forecast-result";
import { DEFAULT_CONFIG, SAMPLE_OPTIONS, configureForDataset, normalizeOptions } from "@/lib/forecast-options";
import { MAX_FILE_SIZE, inspectRecords, readLocalCsv, resolveHistoricalRange, updateHistoricalRange, validateRange } from "@/lib/dataset";
import { createSampleDataset, createSampleForecast } from "@/lib/sample-data";
import { API_BASE, getOptions, mapDataset, predictDataset, uploadDataset } from "@/lib/api";

export function ForecastingTool() {
  const { error: historyError } = useForecastHistory();
  const [dataset, setDataset] = useState(null);
  const [config, setConfig] = useState(DEFAULT_CONFIG);
  const [options, setOptions] = useState(SAMPLE_OPTIONS);
  const [status, setStatus] = useState("empty");
  const [uploadError, setUploadError] = useState("");
  const [predictionError, setPredictionError] = useState("");
  const [result, setResult] = useState(null);
  const requestId = useRef(0);
  const controller = useRef(null);
  const resultRegion = useRef(null);
  const connected = Boolean(API_BASE);
  const busy = status === "uploading" || status === "predicting";
  const rangeError = dataset && !dataset.requires_mapping ? validateRange(config, dataset.date_bounds, options.min_history) : null;

  useEffect(() => () => { requestId.current++; controller.current?.abort(); }, []);

  function invalidate() {
    requestId.current++;
    controller.current?.abort();
    controller.current = new AbortController();
    setResult(null);
    setPredictionError("");
    return { id: requestId.current, signal: controller.current.signal };
  }

  function acceptDataset(next, capabilities) {
    const historyRecord = next.requires_mapping ? null : forecastHistory.addDataset(next);
    setDataset({ ...next, historyId: historyRecord?.id || null });
    const nextOptions = capabilities || SAMPLE_OPTIONS;
    setOptions(nextOptions);
    setConfig((current) => configureForDataset(current, next, nextOptions));
    setStatus(next.requires_mapping ? "mapping" : "ready");
  }

  async function handleUpload(file) {
    const { id, signal } = invalidate();
    setUploadError("");
    setDataset(null);
    setStatus("uploading");
    try {
      if (!file.name.toLowerCase().endsWith(".csv")) throw new Error("Choose a .csv file.");
      if (file.size > MAX_FILE_SIZE) throw new Error("The file exceeds 20 MiB. Choose a smaller CSV.");
      if (!file.size) throw new Error("This file is empty. Choose a CSV with data rows.");
      const next = connected ? await uploadDataset(file, signal) : await readLocalCsv(file);
      let capabilities;
      if (connected && !next.requires_mapping) capabilities = normalizeOptions(await getOptions(next.dataset_id, signal));
      if (id !== requestId.current) return;
      acceptDataset({ ...next, filename: file.name, isSample: false }, capabilities);
    } catch (error) {
      if (id !== requestId.current || error.name === "AbortError") return;
      setUploadError(error.message); setStatus("error");
    }
  }

  async function handleMapping(mapping) {
    const { id, signal } = invalidate();
    setUploadError(""); setStatus("uploading");
    try {
      const mapped = connected ? await mapDataset(dataset.dataset_id, mapping, signal) : inspectRecords(dataset.records, dataset.columns, mapping);
      const capabilities = connected ? normalizeOptions(await getOptions(dataset.dataset_id, signal)) : undefined;
      if (id !== requestId.current) return;
      acceptDataset({ ...dataset, ...mapped, mapping, requires_mapping: false }, capabilities);
    } catch (error) {
      if (id !== requestId.current || error.name === "AbortError") return;
      setUploadError(error.message); setStatus("mapping");
    }
  }

  function handleSample() {
    invalidate(); setUploadError(""); acceptDataset(createSampleDataset());
  }

  function handleRemove() {
    invalidate(); setDataset(null); setUploadError(""); setConfig(DEFAULT_CONFIG); setOptions(SAMPLE_OPTIONS); setStatus("empty");
  }

  function handleChange(patch) {
    invalidate(); setConfig((current) => updateHistoricalRange(current, patch, dataset?.date_bounds)); setStatus(!dataset ? "empty" : dataset.requires_mapping ? "mapping" : "ready");
  }

  async function handlePredict() {
    if (!dataset || dataset.requires_mapping || rangeError || busy || (!dataset.isSample && !connected)) return;
    if (!config.model) return;
    const { id, signal } = invalidate();
    setStatus("predicting");
    try {
      const effectiveConfig = { ...config, ...resolveHistoricalRange(config, dataset.date_bounds) };
      const next = dataset.isSample ? createSampleForecast(dataset, effectiveConfig) : await predictDataset(dataset, effectiveConfig, signal);
      if (id !== requestId.current) return;
      if (!next.history?.length || !next.forecast?.length || next.forecast.some((point) => !Number.isFinite(point.value))) throw new Error("The service returned an incomplete forecast. Please try again.");
      const completed = { ...next, configuration: { ...effectiveConfig, ...next.configuration } };
      forecastHistory.recordForecast(dataset.historyId, dataset, effectiveConfig, completed);
      setResult({ ...completed, requestKey: id }); setStatus("success");
      requestAnimationFrame(() => resultRegion.current?.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth", block: "start" }));
    } catch (error) {
      if (id !== requestId.current || error.name === "AbortError") return;
      setPredictionError(error.message); setStatus("error");
    }
  }

  return (
    <div className="space-y-6">
      {historyError && <Alert variant="destructive"><CircleAlert className="size-4" /><AlertDescription>{historyError}</AlertDescription></Alert>}
      <DatasetUpload dataset={dataset} busy={busy} error={uploadError} onUpload={handleUpload} onSample={handleSample} onRemove={handleRemove} connected={connected}>
        {dataset?.requires_mapping && <ColumnMapping key={dataset.filename} dataset={dataset} onConfirm={handleMapping} busy={busy} />}
      </DatasetUpload>
      <ForecastConfig dataset={dataset} config={config} options={options} onChange={handleChange} onPredict={handlePredict} busy={busy} predicting={status === "predicting"} error={predictionError} rangeError={rangeError} connected={connected} />
      <div ref={resultRegion} className="scroll-mt-6">
        <ForecastResult key={result ? `${result.forecast_id || "sample"}-${result.requestKey}` : "empty"} result={result} predicting={status === "predicting"} />
      </div>
      <p role="status" aria-live="polite" className="sr-only">{status === "uploading" ? "Reading dataset." : status === "mapping" ? "Column mapping required." : status === "ready" ? "Dataset loaded. Configure the forecast." : status === "predicting" ? "Preparing forecast." : status === "success" ? "Forecast ready." : status === "error" ? "An error occurred. Review the message above." : "Upload a CSV or use the sample dataset to begin."}</p>
    </div>
  );
}
