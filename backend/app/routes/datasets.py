"""Dataset HTTP endpoints; parsing and validation live in services."""
from datetime import date
from typing import Optional
from fastapi import APIRouter, File, Form, Query, Request, UploadFile
from starlette.concurrency import run_in_threadpool

from ..errors import APIError
from ..schemas import DatasetMetadata, MappingRequest
from ..services.dataset import apply_mapping, filter_values, metadata, parse_csv

router = APIRouter(prefix="/datasets", tags=["datasets"])


@router.post("", response_model=DatasetMetadata, status_code=201)
async def upload_dataset(request: Request, file: UploadFile = File(...), coverage_confirmed: bool = Form(False), date_format: Optional[str] = Form(None), complete_start_date: Optional[date] = Form(None), complete_end_date: Optional[date] = Form(None)):
    settings = request.app.state.settings
    content = bytearray()
    try:
        while True:
            chunk = await file.read(64 * 1024)
            if not chunk:
                break
            if len(content) + len(chunk) > settings.max_upload_bytes:
                raise APIError(413, "FILE_TOO_LARGE", "The CSV exceeds the 20 MiB upload limit.", "file")
            content.extend(chunk)
        data = await run_in_threadpool(parse_csv, bytes(content), file.filename or "", settings,
                                      coverage_confirmed=coverage_confirmed, date_format=date_format,
                                      complete_start_date=complete_start_date.isoformat() if complete_start_date else None,
                                      complete_end_date=complete_end_date.isoformat() if complete_end_date else None)
        return metadata(request.app.state.store.add_dataset(data))
    finally:
        await file.close()


@router.patch("/{dataset_id}/mapping", response_model=DatasetMetadata)
def update_mapping(dataset_id: str, body: MappingRequest, request: Request):
    store = request.app.state.store
    entry = store.get_dataset(dataset_id)
    data = apply_mapping(entry.value, body)
    return metadata(store.replace_dataset(dataset_id, data))


@router.get("/{dataset_id}/options")
def dataset_options(dataset_id: str, request: Request, field: Optional[str] = Query(None, pattern="^(category|product_id|region)$"), q: str = Query("", max_length=512), limit: int = Query(20, ge=1, le=100)):
    data = request.app.state.store.get_dataset(dataset_id).value
    options = request.app.state.registry.capabilities(data)
    options["requires_mapping"] = data.normalized is None
    if field:
        options["field"] = field
        options["values"] = filter_values(data, field, q, limit)
    return options
