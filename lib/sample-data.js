import { addDays, aggregateOrderCount, inspectRecords } from "./dataset.js";

export function createSampleDataset() {
  const records = [];
  const pattern = [54, 66, 72, 61, 84, 43, 38];
  for (let day = 0; day < 90; day++) {
    const date = addDays("2018-05-01", day);
    const count = pattern[day % 7] + Math.floor(day / 9) + Math.round(Math.sin(day * 1.7) * 7);
    for (let item = 0; item < count; item++) records.push({
      order_id: `sample-${day}-${item}`, date, order_item_id: "1",
      product_id: `product-${item % 8}`, category: ["Home & living", "Electronics", "Sports"][item % 3],
      region: ["SP", "RJ", "MG"][item % 3],
    });
  }
  const columns = Object.keys(records[0]);
  const mapping = Object.fromEntries(columns.map((column) => [column, column]));
  return { ...inspectRecords(records, columns, mapping), filename: "sample_orders.csv", isSample: true };
}

export function createSampleForecast(dataset, config) {
  const history = aggregateOrderCount(dataset.records, dataset.mapping, config.start_date, config.end_date);
  const week = history.slice(-7);
  const forecast = Array.from({ length: Number(config.horizon_steps) }, (_, index) => ({
    date: addDays(config.end_date, index + 1), value: Math.round(week[index % 7].value * (1.025 + index * 0.002) * 10) / 10,
  }));
  return {
    isSample: true, history, forecast, configuration: { ...config },
    requested_model: config.model, resolved_model: null,
    forecast_start: forecast[0].date, forecast_end: forecast.at(-1).date,
    horizon_steps: forecast.length, interval: "daily", unit: "orders", warnings: [],
  };
}
