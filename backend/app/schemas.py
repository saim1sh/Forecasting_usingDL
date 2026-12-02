"""HTTP contracts and the trusted artifact manifest format."""
from datetime import date
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator

Target = Literal["order_count", "quantity", "revenue"]
ModelName = Literal["ann", "lstm", "gru"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class DateBounds(Contract):
    start: date
    end: date


class MappingRequest(Contract):
    mapping: Dict[str, Optional[str]]
    date_format: Optional[str] = Field(default=None, max_length=64)
    coverage_confirmed: Optional[bool] = None
    complete_start_date: Optional[date] = None
    complete_end_date: Optional[date] = None


class ForecastFilters(Contract):
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    category: Optional[str] = Field(default=None, max_length=512)
    product_id: Optional[str] = Field(default=None, max_length=512)
    region: Optional[str] = Field(default=None, max_length=512)


class ForecastRequest(Contract):
    dataset_id: str = Field(min_length=1, max_length=128)
    target: Target = "order_count"
    interval: Literal["daily", "weekly", "monthly"] = "daily"
    horizon_steps: int = Field(default=7, ge=1, le=366, strict=True)
    model: Literal["best", "ann", "lstm", "gru"] = "best"
    filters: ForecastFilters = Field(default_factory=ForecastFilters)


class DatasetMetadata(Contract):
    dataset_id: str
    expires_at: str
    schema_version: str = "1"
    filename: str
    columns: List[str]
    mapping: Dict[str, str]
    mapping_candidates: Dict[str, List[str]]
    missing_fields: List[str]
    row_count: int
    preview: List[Dict[str, str]]
    date_bounds: Optional[DateBounds]
    observed_date_bounds: Optional[DateBounds]
    requires_mapping: bool
    available_targets: List[str]
    filter_values: Dict[str, List[str]]
    coverage_confirmed: bool
    warnings: List[str]


class Point(Contract):
    date: date
    value: float


class ForecastResponse(Contract):
    forecast_id: str
    dataset_id: str
    expires_at: str
    configuration: dict
    requested_model: str
    resolved_model: str
    artifact_version: str
    unit: str
    currency: Optional[str] = None
    interval: str
    horizon_steps: int
    forecast_start: date
    forecast_end: date
    history: List[Point]
    forecast: List[Point]
    warnings: List[str]
    validation_metrics: Optional[Dict[str, float]] = None


class ModelFile(Contract):
    file: str
    input_shape: List[Optional[int]]
    scaler: Optional[str] = None


class Postprocessing(Contract):
    clip_min: Literal[0] = 0
    round_decimals: Optional[int] = Field(default=None, ge=0, le=8)


class ArtifactManifest(Contract):
    version: str = Field(min_length=1)
    schema_version: Literal["1"]
    target: Target
    interval: Literal["daily"]
    unit: str
    currency: Optional[str] = None
    lookback: int = Field(ge=1, le=3650)
    min_history: int = Field(ge=1, le=3650)
    horizons: List[int] = Field(min_length=1)
    feature_order: List[str]
    models: Dict[ModelName, ModelFile]
    scaler: str
    best_model: ModelName
    scope: Literal["global"]
    supported_filters: List[str]
    training_date_bounds: DateBounds
    preparation_policy: Literal["olist_delivered_purchase_date"]
    date_convention: Literal["purchase_date_wall_clock"]
    gap_policy: Literal["zero_if_coverage_confirmed"]
    inference_strategy: Literal["recursive"]
    postprocessing: Postprocessing = Field(default_factory=Postprocessing)
    library_versions: Dict[str, str]
    metrics_file: str = "metrics.json"

    @model_validator(mode="after")
    def compatible(self):
        if self.min_history < self.lookback or self.feature_order != ["value"]:
            raise ValueError("Use a univariate value feature and minimum history >= lookback")
        if self.supported_filters or self.best_model not in self.models:
            raise ValueError("This release supports global scope only and requires a declared best model")
        if not self.horizons or not set(self.horizons).issubset({7, 14, 30}):
            raise ValueError("Supported daily horizons are 7, 14, and 30")
        if self.training_date_bounds.start > self.training_date_bounds.end:
            raise ValueError("Invalid training date bounds")
        units = {"order_count": "orders", "quantity": "items", "revenue": "currency"}
        if self.unit != units[self.target] or (self.target == "revenue" and not self.currency):
            raise ValueError("Target unit or currency is incompatible")
        for name, model in self.models.items():
            expected = [None, self.lookback] if name == "ann" else [None, self.lookback, 1]
            if model.input_shape != expected:
                raise ValueError("Model input shape does not match its architecture/lookback")
        return self
