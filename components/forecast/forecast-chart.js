"use client";

import { CartesianGrid, Line, LineChart, ReferenceLine, XAxis, YAxis } from "recharts";
import { ChartContainer, ChartTooltip, ChartTooltipContent } from "@/components/ui/chart";
import { formatDate } from "@/lib/dataset";

const chartConfig = {
  actual: { label: "Historical", color: "var(--chart-2)" },
  predicted: { label: "Forecast", color: "var(--chart-1)" },
};

export function ForecastChart({ result }) {
  const visibleHistory = result.history.slice(-60);
  const boundary = visibleHistory.at(-1);
  const data = [
    ...visibleHistory.map((point, index) => ({ date: point.date, actual: point.value, predicted: index === visibleHistory.length - 1 ? point.value : null })),
    ...result.forecast.map((point) => ({ date: point.date, actual: null, predicted: point.value })),
  ];
  const valueFormatter = (value) => result.currency
    ? new Intl.NumberFormat("en-US", { style: "currency", currency: result.currency, maximumFractionDigits: 2 }).format(value)
    : `${Number(value).toLocaleString("en-US", { maximumFractionDigits: 1 })} ${result.unit || "orders"}`;

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3 text-xs text-muted-foreground">
        <span>{result.currency || result.unit || "Orders"}</span>
        <div className="flex items-center gap-5" aria-label="Chart legend">
          <span className="flex items-center gap-2"><span className="h-0.5 w-5 bg-chart-2" />Historical</span>
          <span className="flex items-center gap-2"><span className="w-5 border-t-2 border-dashed border-chart-1" />{result.isSample ? "Sample forecast" : "Forecast"}</span>
        </div>
      </div>
      <ChartContainer id="sales-forecast" config={chartConfig} className="h-[260px] w-full aspect-auto sm:h-[300px]" aria-label={`Historical ${result.unit || "orders"} and ${result.isSample ? "illustrative sample" : "future"} forecast. A data table follows the chart.`}>
        <LineChart accessibilityLayer data={data} margin={{ top: 22, right: 16, bottom: 0, left: -18 }}>
          <CartesianGrid vertical={false} strokeDasharray="3 4" />
          <XAxis dataKey="date" tickLine={false} axisLine={false} minTickGap={40} tickMargin={12} tickFormatter={(value) => formatDate(value, { year: undefined })} />
          <YAxis tickLine={false} axisLine={false} tickMargin={10} width={56} allowDecimals={false} domain={[0, "auto"]} />
          <ChartTooltip content={<ChartTooltipContent labelFormatter={(_, payload) => formatDate(payload[0]?.payload.date)} formatter={(value, name) => <div className="flex min-w-40 items-center justify-between gap-5"><span className="text-muted-foreground">{chartConfig[name]?.label || name}</span><span className="font-mono font-medium">{valueFormatter(value)}</span></div>} />} />
          {boundary && <ReferenceLine x={boundary.date} stroke="var(--muted-foreground)" strokeDasharray="4 4" strokeOpacity={0.5} label={{ value: "Forecast starts", position: "insideTopRight", fill: "var(--muted-foreground)", fontSize: 11, dy: -18 }} />}
          <Line type="linear" dataKey="actual" stroke="var(--color-actual)" strokeWidth={2} dot={false} activeDot={{ r: 4 }} isAnimationActive={false} />
          <Line type="linear" dataKey="predicted" stroke="var(--color-predicted)" strokeWidth={2} strokeDasharray="5 4" dot={false} activeDot={{ r: 4 }} isAnimationActive={false} />
        </LineChart>
      </ChartContainer>
      {(result.history.length > 60 || result.history_truncated) && <p className="mt-3 text-xs text-muted-foreground">Showing the last 60 historical intervals. The forecast uses your full selected range.</p>}
    </div>
  );
}
