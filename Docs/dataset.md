# Dataset and preprocessing

[← Project overview](./project.md) · [Model](./model.md) · [API](./API.md)

## Input strategy

The first version accepts one normalized UTF-8 CSV at a time. Inspect and join raw files from the [Olist source dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) in a notebook to prepare this CSV. Verify source field names, statuses, and date coverage against the actual files and record them in the preparation notebook.

Each row in the upload-ready CSV represents one order item. Do not copy order-level totals into multiple item rows and then sum them as revenue.

## Canonical schema

- `order_id`: required; key for counting unique orders.
- `date`: required; purchase date/time with a documented timezone convention.
- `order_item_id`: required for item-level data; unique together with `order_id`.
- `quantity`: required for quantity forecasting; a non-negative number. If each Olist item row represents one unit, explicitly set it to `1` during preparation.
- `revenue`: required for revenue forecasting; non-negative item merchandise value excluding freight.
- `product_id`, `category`, `region`: optional filter columns.
- `currency`: required for revenue forecasting; a consistent ISO currency code. Set `BRL` during normalized Olist export preparation. Reject mixed currencies.

Auto-map exact canonical names. Suggest known aliases as candidates, asking users to confirm when multiple mappings are possible. Keep Predict disabled until required mappings are complete. Matching columns alone does not establish that a different retailer's data is suitable for the trained model; limit the first release to documented Olist-compatible data.

## Olist preparation

1. Join orders and items using the correct keys; add category from products and region from customers when needed.
2. Define included order statuses in advance. The initial plan uses delivered orders by purchase date, making the target a fulfilled-sales proxy rather than demand from all placed orders. Apply the same policy to training and uploads.
3. Do not calculate revenue by joining payment records directly to item rows; multiple payments and items can multiply rows.
4. Use customer state/region for the region filter. Show a country filter only when an explicit column contains varied countries; omit it for a single-country dataset.
5. Exclude or flag truncated starting/ending periods. The maximum date does not necessarily represent a complete day. Record complete historical bounds in metadata.
6. Export the normalized CSV, schema version, and preparation notes after removing private customer attributes.

## Aggregation definitions

- Order count: `nunique(order_id)` within an interval. With category/product filters, count unique orders containing items in that subset.
- Quantity: `sum(quantity)`.
- Revenue: `sum(revenue)`; item merchandise revenue, excluding profit and payment totals.
- Apply filters before aggregation. An order may span multiple categories, so category-level order counts cannot be summed to recover the overall count.
- Reindex to a daily calendar. Fill missing sales days with zero only when observation coverage is confirmed; missing collection data must not become zero sales.
- Future weekly policy: Monday–Sunday. Monthly policy: calendar months. Exclude partial intervals and report complete bounds. Train native interval models separately.

## Validation and filters

Return actionable errors for malformed CSVs, duplicate item keys, invalid dates/numbers, missing required values, and inconsistent currencies. Do not silently drop these records. Missing optional category/region values may use an explicit unknown label.

Keep the date range within observed complete history. Check minimum inference history **after** filtering and aggregation. Reject prediction when a product/category subset has too little history or is incompatible with the model's scope. Obtain supported targets/filters from the API rather than guessing in the frontend.

Share scaler usage, date features, and aggregation code between training and inference. See [Evaluation](./evaluation.md) for leakage prevention.
