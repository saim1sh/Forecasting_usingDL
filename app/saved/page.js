import { HistoryList } from "@/components/history/history-list";

export const metadata = { title: "Saved — Forecast" };

export default function SavedPage() {
  return (
    <main id="main-content" className="mx-auto min-h-[65vh] max-w-5xl px-5 pt-10 sm:px-8 sm:pt-12">
      <div className="mb-7">
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Saved</h1>
        <p className="mt-3 text-base leading-relaxed text-muted-foreground">Forecasts and datasets you have saved for quick access.</p>
      </div>
      <HistoryList savedOnly />
    </main>
  );
}
