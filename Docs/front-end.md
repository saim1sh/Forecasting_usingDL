# Frontend

[← Project overview](./project.md) · [File structure](./structure.md) · [API](./API.md)

## Layout and page

Use one main page at `/` with three sections in sequence. Users should reach results without changing routes. Separate Markdown topics do not require separate UI pages. If additional pages become necessary, they will share the header, content width, and theme from `app/layout.js`.

- Header: compact project title, short description, and light/dark toggle.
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
- Summarize unknown columns and validation warnings. Keep configuration disabled for invalid files.

## 02 — Forecast Configuration

- Target: Daily Order Count initially; add quantity/revenue when supported.
- Interval: Daily initially. Disable Weekly/Monthly with an explanation until compatible artifacts exist.
- Duration: 7/14/30 days for Daily. Future native weekly models may offer 1/2/4 weeks and monthly models 1/3/6 months. The capability response determines available values.
- Model: Best Performing Model (Recommended), ANN, LSTM, and GRU; show only available models.
- Optional filters: category, product, region, and historical date range. Hide controls for missing columns; explain disabled controls when a column exists but the model does not support it.
- Defaults: the full available historical range and all categories/products/regions.
- Restrict the date picker to dataset bounds and validate those bounds again in the backend.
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
