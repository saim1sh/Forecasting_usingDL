"use client";

import { CircleAlert, LoaderCircle, Play } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { SectionHeading } from "./section-heading";
import { HistoricalData } from "./historical-data";
import { ConfigurationSummary } from "./configuration-summary";

function SelectField({ id, label, value, items, onChange, disabled, description }) {
  return (
    <div className="space-y-2">
      <Label htmlFor={id}>{label}</Label>
      <Select value={value} disabled={disabled || !items.length} onValueChange={onChange}>
        <SelectTrigger type="button" id={id} className="h-10! w-full bg-card" aria-describedby={description ? `${id}-help` : undefined}><SelectValue placeholder="Not available" /></SelectTrigger>
        <SelectContent position="popper" align="start">{items.map((item) => <SelectItem key={item.value} value={item.value} disabled={item.disabled}>{item.label}{item.disabled && " — unavailable"}</SelectItem>)}</SelectContent>
      </Select>
      {description && <p id={`${id}-help`} className="text-xs leading-relaxed text-muted-foreground">{description}</p>}
    </div>
  );
}

export function ForecastConfig({ dataset, config, options, onChange, onPredict, busy, predicting, error, rangeError, connected }) {
  const ready = Boolean(dataset && !dataset.requires_mapping);
  const canChooseSettings = !busy;
  const hasModels = options.models.some((model) => !model.disabled);

  return (
    <section aria-label="Forecast configuration">
      <Card className="gap-0 overflow-hidden py-5 shadow-xs sm:py-6">
        <SectionHeading number="02" title="Forecast configuration" description="Choose what to forecast and how far ahead.">
          {(!connected || dataset?.isSample) && <Badge variant="secondary" className="font-normal">Preview settings</Badge>}
        </SectionHeading>
        <CardContent className="px-5 pt-5 sm:px-6 sm:pt-6">
          <form onSubmit={(event) => { event.preventDefault(); onPredict(); }}>
            <div className="grid gap-x-6 gap-y-5 sm:grid-cols-2">
              <SelectField id="target" label="Forecast target" value={config.target} items={options.targets} onChange={(value) => onChange({ target: value })} disabled={!canChooseSettings} description="Quantity and revenue require their own trained models." />
              <SelectField id="interval" label="Time interval" value={config.interval} items={options.intervals} onChange={(value) => onChange({ interval: value })} disabled={!canChooseSettings} description="Weekly and monthly intervals require compatible models." />
              <SelectField id="duration" label="Forecast duration" value={config.horizon_steps} items={options.horizons} onChange={(value) => onChange({ horizon_steps: value })} disabled={!canChooseSettings} />
              <SelectField id="model" label="Model" value={config.model} items={options.models} onChange={(value) => onChange({ model: value })} disabled={!canChooseSettings} description={dataset?.isSample ? "Model selection is a preview; no trained model is connected." : connected ? "Recommended model is selected using stored validation scores." : "Selection preview only. Connect the forecasting service to run a trained model."} />
            </div>
            <Separator className="my-6" />
            <HistoricalData dataset={dataset} config={config} busy={busy} onChange={onChange} rangeError={rangeError} minimumHistory={options.min_history} />
            {ready && !dataset.isSample && (!connected || !hasModels) && <Alert className="mt-5"><CircleAlert className="size-4" /><AlertDescription>{connected ? "No compatible model is available for this dataset. Upload validation is still available." : "Forecasting service is not connected. Use the sample dataset to explore the result preview."}</AlertDescription></Alert>}
            {error && <Alert variant="destructive" className="mt-5"><CircleAlert className="size-4" /><AlertDescription>{error}</AlertDescription></Alert>}
            <div className="mt-6 flex flex-col justify-between gap-4 rounded-lg border bg-muted/25 p-4 sm:flex-row sm:items-center">
              <ConfigurationSummary config={config} ready={ready} isSample={dataset?.isSample} options={options} />
              <Button type="submit" disabled={!ready || busy || Boolean(rangeError) || (!dataset?.isSample && (!connected || !hasModels))} className="h-10 shrink-0 gap-2 px-5">
                {predicting ? <LoaderCircle className="size-4 animate-spin" /> : <Play className="size-3.5 fill-current" />}
                {predicting ? "Predicting…" : "Predict"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </section>
  );
}
