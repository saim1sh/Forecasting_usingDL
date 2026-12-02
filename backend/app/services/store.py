"""Bounded, process-local cache. Use exactly one API worker."""
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
from threading import RLock
from typing import Any, Callable, Optional
from uuid import uuid4

from ..config import Settings
from ..errors import APIError


def utc_now():
    return datetime.now(timezone.utc)


@dataclass
class Entry:
    id: str
    value: Any
    expires_at: datetime
    size: int
    dataset_id: Optional[str] = None


class MemoryStore:
    def __init__(self, settings: Settings, clock: Callable = utc_now):
        self.settings = settings
        self.clock = clock
        self.datasets = {}
        self.forecasts = {}
        self.expired = OrderedDict()
        self.lock = RLock()

    def _mark_expired(self, key):
        self.expired[key] = self.clock() + timedelta(seconds=self.settings.ttl_seconds)
        while len(self.expired) > 1024:
            self.expired.popitem(last=False)

    def cleanup(self):
        with self.lock:
            now = self.clock()
            for key, entry in list(self.datasets.items()):
                if entry.expires_at <= now:
                    del self.datasets[key]
                    self._mark_expired(key)
            for key, entry in list(self.forecasts.items()):
                if entry.expires_at <= now or entry.dataset_id not in self.datasets:
                    del self.forecasts[key]
                    self._mark_expired(key)
            for key, deadline in list(self.expired.items()):
                if deadline <= now:
                    del self.expired[key]

    def _get(self, collection, key):
        self.cleanup()
        if key in collection:
            return collection[key]
        if key in self.expired:
            raise APIError(410, "EXPIRED_ID", "This dataset or forecast has expired. Upload the dataset again.")
        raise APIError(404, "UNKNOWN_ID", "The requested dataset or forecast was not found.")

    def get_dataset(self, key):
        with self.lock:
            return self._get(self.datasets, key)

    def get_forecast(self, key):
        with self.lock:
            return self._get(self.forecasts, key)

    def _used(self):
        return sum(entry.size for entry in [*self.datasets.values(), *self.forecasts.values()])

    def add_dataset(self, data):
        with self.lock:
            self.cleanup()
            if len(self.datasets) >= self.settings.max_datasets:
                raise APIError(422, "DATASET_CAPACITY", "The temporary dataset limit is reached. Wait for an upload to expire.")
            if self._used() + data.memory_bytes > self.settings.cache_bytes:
                raise APIError(422, "CACHE_CAPACITY", "The temporary data cache is full. Use a smaller dataset or wait for expiry.")
            key = uuid4().hex
            entry = Entry(key, data, self.clock() + timedelta(seconds=self.settings.ttl_seconds), data.memory_bytes)
            self.datasets[key] = entry
            return entry

    def replace_dataset(self, key, data):
        with self.lock:
            previous = self._get(self.datasets, key)
            if self._used() - previous.size + data.memory_bytes > self.settings.cache_bytes:
                raise APIError(422, "CACHE_CAPACITY", "The mapped dataset exceeds the remaining cache budget.")
            entry = Entry(key, data, previous.expires_at, data.memory_bytes)
            self.datasets[key] = entry
            for forecast_id, forecast in list(self.forecasts.items()):
                if forecast.dataset_id == key:
                    del self.forecasts[forecast_id]
                    self._mark_expired(forecast_id)
            return entry

    def add_forecast(self, dataset_entry, value):
        with self.lock:
            current = self._get(self.datasets, dataset_entry.id)
            if current is not dataset_entry:
                raise APIError(422, "DATASET_CHANGED", "Dataset mapping changed during prediction. Try again.")
            key = uuid4().hex
            value = {**value, "forecast_id": key, "expires_at": current.expires_at.isoformat()}
            size = len(json.dumps(value, allow_nan=False).encode("utf-8"))
            if self._used() + size > self.settings.cache_bytes:
                raise APIError(422, "CACHE_CAPACITY", "There is not enough temporary cache space for this forecast.")
            self.forecasts[key] = Entry(key, value, current.expires_at, size, current.id)
            return value
