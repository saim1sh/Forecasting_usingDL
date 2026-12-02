"""CSV parsing, explicit column mapping, and normalized item validation."""
import csv
from dataclasses import dataclass, field
from datetime import datetime
import io
import re
from typing import Optional

import numpy as np
import pandas as pd

from ..config import Settings
from ..errors import APIError

REQUIRED = ("date", "order_id", "order_item_id")
ALIASES = {
    "date": ("date", "purchase_date", "order_date", "order_purchase_timestamp"),
    "order_id": ("order_id", "order_number"), "order_item_id": ("order_item_id", "item_id"),
    "quantity": ("quantity", "qty"), "revenue": ("revenue", "price", "item_revenue"),
    "category": ("category", "product_category_name"), "product_id": ("product_id",),
    "region": ("region", "customer_state", "state"), "currency": ("currency",),
}
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ISO_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?$")


@dataclass
class DatasetData:
    raw: pd.DataFrame
    filename: str
    mapping: dict
    candidates: dict
    normalized: Optional[pd.DataFrame] = None
    date_format: Optional[str] = None
    coverage_confirmed: bool = False
    complete_start_date: Optional[str] = None
    complete_end_date: Optional[str] = None
    date_bounds: Optional[dict] = None
    observed_date_bounds: Optional[dict] = None
    warnings: list = field(default_factory=list)

    @property
    def missing(self):
        return [name for name in REQUIRED if not self.mapping.get(name)]

    @property
    def memory_bytes(self):
        return 4096 + int(self.raw.memory_usage(index=True, deep=True).sum()) + (int(self.normalized.memory_usage(index=True, deep=True).sum()) if self.normalized is not None else 0)


def parse_csv(content: bytes, filename: str, settings: Settings, **declarations):
    if not filename.lower().endswith(".csv"):
        raise APIError(422, "INVALID_FILE_TYPE", "Choose a UTF-8 .csv file.", "file")
    if len(content) > settings.max_upload_bytes:
        raise APIError(413, "FILE_TOO_LARGE", "The CSV exceeds the 20 MiB upload limit.", "file")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise APIError(422, "INVALID_ENCODING", "Save the CSV as UTF-8 and upload it again.", "file")
    if "\x00" in text:
        raise APIError(422, "INVALID_CSV", "The upload contains binary data rather than a valid CSV.", "file")
    try:
        reader = csv.reader(io.StringIO(text, newline=""), strict=True)
        columns = [column.strip() for column in next(reader)]
        if not columns or any(not column for column in columns) or len(set(column.casefold() for column in columns)) != len(columns):
            raise APIError(422, "INVALID_HEADERS", "CSV headers must be non-empty and unique, ignoring case.", "file")
        if len(columns) > settings.max_columns:
            raise APIError(422, "CSV_TOO_COMPLEX", "The CSV contains too many columns.", "file")
        rows = []
        for index, row in enumerate(reader, start=2):
            if not row or all(not cell.strip() for cell in row):
                continue
            if len(row) != len(columns):
                raise APIError(422, "INVALID_CSV", "A row has a different number of fields than the header.", "file", {"row": index})
            rows.append([value.strip() for value in row])
            if len(rows) > settings.max_rows or len(rows) * len(columns) > settings.max_cells:
                raise APIError(422, "CSV_TOO_COMPLEX", "Use fewer rows or columns for this local forecasting service.", "file")
    except (csv.Error, StopIteration):
        raise APIError(422, "INVALID_CSV", "The CSV is empty or malformed. Include a header and valid data rows.", "file")
    if not rows:
        raise APIError(422, "EMPTY_DATASET", "The CSV contains no data rows.", "file")
    raw = pd.DataFrame(rows, columns=columns)
    candidates = {field: [column for column in columns if column.lower() in aliases] for field, aliases in ALIASES.items()}
    mapping = {}
    for name, matches in candidates.items():
        exact = next((column for column in matches if column.lower() == name), None)
        mapping[name] = exact or (matches[0] if len(matches) == 1 else "")
    data = DatasetData(raw=raw, filename=filename, mapping=mapping, candidates=candidates, **declarations)
    return normalize_dataset(data) if not data.missing else data


def _parse_date(value, date_format):
    try:
        if date_format:
            parsed = datetime.strptime(value, date_format)
        else:
            if not (ISO_DATE.fullmatch(value) or ISO_TIMESTAMP.fullmatch(value)):
                raise ValueError()
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        # Purchase-date wall-clock policy; do not shift an order to another day via UTC.
        return pd.Timestamp(parsed.date()).as_unit("ns")
    except (ValueError, OverflowError, pd.errors.OutOfBoundsDatetime):
        raise APIError(422, "INVALID_DATE", "Use ISO dates/timestamps, or confirm an explicit date_format in the mapping request.", "mapping.date")


def normalize_dataset(data: DatasetData):
    if data.missing:
        raise APIError(422, "MAPPING_REQUIRED", "Map every required field before forecasting.", "mapping", {"missing_fields": data.missing})
    mapped = {key: value for key, value in data.mapping.items() if value}
    if set(mapped) - set(ALIASES) or any(column not in data.raw.columns for column in mapped.values()):
        raise APIError(422, "INVALID_MAPPING", "Mapping must reference known canonical fields and existing CSV columns.", "mapping")
    if len(set(mapped.values())) != len(mapped):
        raise APIError(422, "INVALID_MAPPING", "Map each source column to only one canonical field.", "mapping")
    frame = pd.DataFrame({name: data.raw[column].copy() for name, column in mapped.items()})
    for name in REQUIRED:
        if frame[name].eq("").any():
            raise APIError(422, "MISSING_VALUES", "Required columns cannot contain empty values.", name)
    if frame.duplicated(["order_id", "order_item_id"]).any():
        raise APIError(422, "DUPLICATE_ITEM", "Duplicate order/item keys found. Remove duplicate items before uploading.", "order_item_id")
    frame["date"] = frame["date"].map(lambda value: _parse_date(value, data.date_format))
    if frame.groupby("order_id")["date"].nunique().gt(1).any():
        raise APIError(422, "INCONSISTENT_ORDER_DATE", "Items in the same order must share a purchase date.", "date")
    for name in ("quantity", "revenue"):
        if name in frame:
            numbers = pd.to_numeric(frame[name], errors="coerce")
            if not np.isfinite(numbers).all() or numbers.lt(0).any():
                raise APIError(422, "INVALID_NUMBER", "Values must be finite, non-negative numbers with no missing entries.", name)
            frame[name] = numbers.astype(float)
    if "currency" in frame:
        if frame.currency.eq("").any() or frame.currency.nunique() != 1 or not re.fullmatch(r"[A-Z]{3}", frame.currency.iloc[0]):
            raise APIError(422, "INVALID_CURRENCY", "Use one consistent, uppercase three-letter currency code.", "currency")
    for name in ("category", "product_id", "region"):
        if name in frame:
            frame[name] = frame[name].replace("", "Unknown")
    observed_start, observed_end = frame.date.min(), frame.date.max()
    date_only = all(ISO_DATE.fullmatch(value) for value in data.raw[data.mapping["date"]]) or (data.date_format and not any(token in data.date_format for token in ("%H", "%I", "%M", "%S", "%X", "%c")))
    start = observed_start if date_only else observed_start + pd.Timedelta(days=1)
    end = observed_end if date_only else observed_end - pd.Timedelta(days=1)
    warnings = []
    if date_only:
        warnings.append("Normalized date-only rows are treated as complete-day observations. Confirm source coverage before forecasting.")
    else:
        warnings.append("Timestamp boundary days are excluded because their completeness cannot be inferred.")
    for name, declared in (("start", data.complete_start_date), ("end", data.complete_end_date)):
        if declared:
            value = pd.Timestamp(declared)
            if value < observed_start or value > observed_end:
                raise APIError(422, "INVALID_COVERAGE", "Declared complete dates must be within observed dates.", "complete_" + name + "_date")
            if name == "start":
                start = value
            else:
                end = value
    if start > end:
        raise APIError(422, "NO_COMPLETE_DAYS", "No complete historical days remain. Supply normalized daily data or explicitly declare complete date bounds.", "date")
    unknown = set(data.raw.columns) - set(mapped.values())
    if unknown:
        warnings.append("Unmapped columns are excluded from forecasting: " + ", ".join(sorted(unknown)))
    if "revenue" in frame and "currency" not in frame:
        warnings.append("Revenue forecasting requires a consistent currency column.")
    data.normalized = frame
    data.date_bounds = {"start": start.date().isoformat(), "end": end.date().isoformat()}
    data.observed_date_bounds = {"start": observed_start.date().isoformat(), "end": observed_end.date().isoformat()}
    data.warnings = warnings
    return data


def apply_mapping(data, request):
    unknown = set(request.mapping) - set(ALIASES)
    if unknown:
        raise APIError(422, "INVALID_MAPPING", "Unknown canonical mapping fields.", "mapping", {"fields": sorted(unknown)})
    mapping = {**data.mapping, **{key: value or "" for key, value in request.mapping.items()}}
    next_data = DatasetData(
        raw=data.raw, filename=data.filename, mapping=mapping, candidates=data.candidates,
        date_format=request.date_format if request.date_format is not None else data.date_format,
        coverage_confirmed=request.coverage_confirmed if request.coverage_confirmed is not None else data.coverage_confirmed,
        complete_start_date=request.complete_start_date.isoformat() if request.complete_start_date else data.complete_start_date,
        complete_end_date=request.complete_end_date.isoformat() if request.complete_end_date else data.complete_end_date,
    )
    return normalize_dataset(next_data)


def available_targets(data):
    if data.normalized is None:
        return []
    columns = data.normalized.columns
    return ["order_count"] + (["quantity"] if "quantity" in columns else []) + (["revenue"] if "revenue" in columns and "currency" in columns else [])


def filter_values(data, name, query="", limit=100):
    if data.normalized is None or name not in data.normalized:
        return []
    values = sorted(str(value) for value in data.normalized[name].unique())
    return [value for value in values if query.casefold() in value.casefold()][:limit]


def metadata(entry):
    data = entry.value
    return {
        "dataset_id": entry.id, "expires_at": entry.expires_at.isoformat(), "schema_version": "1",
        "filename": data.filename, "columns": list(data.raw.columns), "mapping": data.mapping,
        "mapping_candidates": data.candidates, "missing_fields": data.missing, "row_count": len(data.raw),
        "preview": data.raw.head(5).to_dict(orient="records"), "date_bounds": data.date_bounds,
        "observed_date_bounds": data.observed_date_bounds, "requires_mapping": data.normalized is None,
        "available_targets": available_targets(data), "coverage_confirmed": data.coverage_confirmed,
        "filter_values": {name: filter_values(data, name, limit=20) for name in ("category", "product_id", "region") if data.mapping.get(name)},
        "warnings": data.warnings,
    }
