"""Configuration for the single-process local forecasting service."""
from dataclasses import dataclass, field
import os
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    max_upload_bytes: int = 20 * 1024 * 1024
    max_datasets: int = 5
    cache_bytes: int = 200 * 1024 * 1024
    ttl_seconds: int = 3600
    cleanup_seconds: float = 60
    max_rows: int = 250_000
    max_columns: int = 64
    max_cells: int = 2_000_000
    artifact_dir: Path = field(default_factory=lambda: Path(os.getenv("FORECAST_ARTIFACT_DIR", str(Path(__file__).resolve().parents[1] / "artifacts"))))
    frontend_origins: tuple = field(default_factory=lambda: tuple(origin.strip() for origin in os.getenv("FORECAST_FRONTEND_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if origin.strip()))
