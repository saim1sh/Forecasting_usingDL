import { Clock3 } from "lucide-react";

export function ConfigurationSummary({ config, ready, isSample, options }) {
  const label = (items, value, fallback) => items?.find((item) => item.value === value)?.label || fallback;
  return (
    <div className="flex items-start gap-2 text-sm leading-relaxed text-muted-foreground">
      <Clock3 className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
      <p>
        <span className="text-foreground">{label(options.targets, config.target, "Order count")}</span>
        {" · "}{label(options.intervals, config.interval, "Daily")}{" · "}{label(options.horizons, config.horizon_steps, `${config.horizon_steps} steps`)}
        {isSample && <span className="block text-xs">Sample walkthrough only. Model choices do not change the illustrative values.</span>}
        {!ready && <span className="block text-xs">Choose your settings, then upload a dataset to predict.</span>}
      </p>
    </div>
  );
}
