"use client";

import { useSyncExternalStore } from "react";
import { forecastHistory, HISTORY_KEY } from "@/lib/forecast-history";

function subscribe(listener) {
  const unsubscribe = forecastHistory.subscribe(listener);
  const onStorage = (event) => {
    if (event.key === HISTORY_KEY || event.key === null) forecastHistory.refresh();
  };
  window.addEventListener("storage", onStorage);
  return () => { unsubscribe(); window.removeEventListener("storage", onStorage); };
}

export function useForecastHistory() {
  return useSyncExternalStore(subscribe, forecastHistory.getSnapshot, forecastHistory.getServerSnapshot);
}
