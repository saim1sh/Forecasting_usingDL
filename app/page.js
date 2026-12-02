import { ForecastingTool } from "@/components/forecast/forecasting-tool";

export default function Home() {
  return (
    <main id="main-content" className="mx-auto max-w-5xl px-5 pt-10 sm:px-8 sm:pt-12">
      <div className="mb-9">
        <p className="mb-2 text-sm font-medium text-muted-foreground">A clearer view of what comes next</p>
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Sales forecasting</h1>
        <p className="mt-3 max-w-xl text-base leading-relaxed text-muted-foreground">
          Upload your order history, choose your settings, and turn past sales into a forecast.
        </p>
      </div>
      <ForecastingTool />
    </main>
  );
}
