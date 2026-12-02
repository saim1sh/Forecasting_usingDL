# Frontend

[← Project overview](./project.md) · [File structure](./structure.md) · [API](./API.md)

## Layout and page

Use one main page at `/` with three sections in sequence. Users should reach results without changing routes. Separate Markdown topics do not require separate UI pages. The `/history` and `/saved` pages share the header, content width, and theme from `app/layout.js`.

- Header: compact project title, short description, History and Saved navigation with icons, and the existing light/dark toggle. No other navigation options are needed.
- Main: centered `max-w-5xl`, with two-column configuration fields on desktop and one column on mobile.
- Result: a full-width chart below configuration.
- Footer: a short academic-project note without extra navigation.

## shadcn/ui and theme

Add actual shadcn/ui component source to `components/ui/`. Custom controls that merely look similar do not count as using shadcn. Follow the official [theming guide](https://ui.shadcn.com/docs/theming) and use semantic CSS variables.

- Neutral backgrounds, readable foregrounds, muted helper text, and subtle borders.
- Charcoal primary actions and one restrained blue accent for forecast charts.
- A shared token system for light/dark themes: `background`, `foreground`, `card`, `muted`, `primary`, `border`, `ring`, and `chart-*`.
- The existing Geist font, moderate corner radii, consistent spacing, and limited shadows.
- Avoid gradient heroes, floating decorations, oversized statistic cards, and unnecessary animation.

Enable CSS variables in `components.json`; define tokens in `app/globals.css`. Place the theme preference provider in `components/theme-provider.js`.

## 01 — Dataset Upload

- Use `Card`, `Input type="file"`, `Button`, `Alert`, and `Table`.
- Support click-to-upload; drag-and-drop is optional. Accept `.csv` files with a proposed 20 MiB maximum.
- After upload, show the filename, row count, historical date bounds, and a small preview.
- Detect columns in the backend. Show `Select` controls for required fields when mappings are ambiguous.
- Summarize unknown columns and validation warnings. Keep historical dates and prediction disabled for invalid files; settings can still be explored.

## 02 — Forecast Configuration

Setting dropdowns can be opened before uploading data; selected model and duration are preserved when supported by the uploaded dataset. Local CSVs retain preview model choices. Historical dates and Predict still require a valid dataset, and real prediction requires a connected service. Unsupported targets and intervals remain disabled with explanations. Unsupported subset filters are represented by a scope note rather than inactive dropdowns.

- Target: Daily Order Count initially; add quantity/revenue when supported.
- Interval: Daily initially. Disable Weekly/Monthly with an explanation until compatible artifacts exist.
- Duration: 7/14/30 days for Daily. Future native weekly models may offer 1/2/4 weeks and monthly models 1/3/6 months. The capability response determines available values.
- Model: Best Performing Model (Recommended), ANN, LSTM, and GRU; show only available models.
- Historical date filters use direct date entry and a shadcn Calendar. Category/product/region columns are detected, but the current global model displays its all-data scope in a note; enable subset controls only when supported by a validated model.
- Defaults: the full available historical range and all categories/products/regions.
- Restrict both calendars to the full dataset bounds. Moving a date past the other endpoint adjusts that endpoint, so neither calendar becomes locked to the prior selection. Direct input outside dataset bounds shows a validation error.
- Blank optional dates resolve to dataset boundaries for validation, prediction, and saved history. Use full date range resets both fields. Display available bounds, selected day count, and minimum history; explain that a valid upload or sample is required before date selection.
- Show a short configuration summary and one primary `Predict` button.

Use `Select`, `Label`, `Input`, `Popover`, `Calendar`, `Button`, `Badge`, and `Separator`. Add a searchable combobox for large product lists only if needed; another UI kit is unnecessary.

## 03 — Forecast Result

The official [shadcn Chart](https://ui.shadcn.com/docs/components/chart) is built on Recharts. Use it for the line chart.

- Match the title to the target: Predicted Orders / Quantity / Revenue.
- Show historical actual values as a line and future predictions as a dashed line, with a clear forecast boundary.
- Tooltips show date, value, and unit; revenue uses the currency in CSV metadata.
- Display the selected model, forecast start/end, interval, and horizon. Resolve Best to the actual model name as well.
- Provide `Export Forecast CSV` and a small accessible results table.
- Show confidence intervals only if statistically validated, never as decorative bands.

## State and usability

Represent `empty → uploading → mapping/ready → predicting → success/error` explicitly. Disable relevant buttons while loading, show status text, and place form errors beside their fields. Provide keyboard navigation, visible focus, and a text/table alternative for charts.

Invalidate previous results and exports when the upload or configuration changes. A late response from an earlier request must not overwrite results for newer settings. If demo mode exists, label its chart “Sample preview — no model connected”.

Build small reusable components and let the page assemble them. The frontend must not determine model paths, scaler paths, or preprocessing rules.

## History and Saved

- `/history` records each successfully validated dataset. Before a forecast is completed, its entry shows “No prediction yet”.
- The first completed forecast updates its upload entry; subsequent predictions create separate snapshots with their own settings and values.
- Each entry shows the dataset filename, row count, timestamp, model, horizon, and predicted total when available. Expand it for the chart, historical selection, full forecast table, and CSV export.
- A heart button saves or unsaves an entry. Saved entries appear first in History and are the only entries on `/saved`.
- Sample datasets/results retain their sample labels in both pages and exports.
- Browser localStorage persists metadata and result snapshots across refreshes. Raw uploaded CSV rows are not stored. This history is local to the current browser/origin and disappears if site storage is cleared.
- Retain up to 50 entries within a 2 MiB application budget, evicting older unsaved entries first. Saved entries are never automatically evicted. Show an error if saved entries fill the capacity or storage is unavailable.
- Snapshots preserve the last 60 historical points and all forecast values. Archived CSV exports are generated from these stored forecast values, without depending on an unexpired backend session.
- No database, authentication, or new backend endpoint is introduced.
