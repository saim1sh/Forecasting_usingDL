"""Run from the repository root: python -m uvicorn backend.app.main:app."""
import asyncio
from contextlib import asynccontextmanager, suppress
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from .config import Settings
from .errors import APIError
from .routes import datasets, forecasts
from .services.inference import ModelRegistry
from .services.store import MemoryStore

logger = logging.getLogger(__name__)


class UploadBodyLimit:
    """Limit streamed multipart bodies before the framework spools the file."""
    def __init__(self, app, limit):
        self.app, self.limit = app, limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST" or scope["path"].rstrip("/") != "/datasets":
            return await self.app(scope, receive, send)
        size = 0
        async def limited_receive():
            nonlocal size
            message = await receive()
            if message["type"] == "http.request":
                size += len(message.get("body", b""))
                if size > self.limit:
                    raise APIError(413, "FILE_TOO_LARGE", "The upload exceeds the maximum request size.", "file")
            return message
        try:
            await self.app(scope, limited_receive, send)
        except APIError as error:
            await JSONResponse(error.payload(), status_code=error.status)(scope, receive, send)


def create_app(settings=None, store=None, registry=None):
    settings = settings or Settings()
    cache = store or MemoryStore(settings)

    @asynccontextmanager
    async def lifespan(application):
        application.state.registry = registry if registry is not None else await asyncio.to_thread(ModelRegistry.discover, settings.artifact_dir)
        async def cleanup_loop():
            while True:
                await asyncio.sleep(settings.cleanup_seconds)
                cache.cleanup()
        task = asyncio.create_task(cleanup_loop())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    application = FastAPI(title="E-commerce Sales Forecasting API", version="0.1.0", lifespan=lifespan)
    application.state.settings = settings
    application.state.store = cache
    application.add_middleware(UploadBodyLimit, limit=settings.max_upload_bytes + 64 * 1024)
    application.add_middleware(CORSMiddleware, allow_origins=list(settings.frontend_origins), allow_credentials=False,
                               allow_methods=["GET", "POST", "PATCH"], allow_headers=["Content-Type"], expose_headers=["Content-Disposition"])

    @application.exception_handler(APIError)
    async def api_error_handler(_request: Request, error: APIError):
        return JSONResponse(error.payload(), status_code=error.status)

    @application.exception_handler(RequestValidationError)
    async def validation_handler(_request: Request, error: RequestValidationError):
        issues = [{"field": ".".join(str(part) for part in issue["loc"]), "message": issue["msg"]} for issue in error.errors()]
        return JSONResponse(APIError(422, "INVALID_REQUEST", "Check the request fields and try again.", details={"issues": issues}).payload(), status_code=422)

    @application.exception_handler(HTTPException)
    async def http_error_handler(_request: Request, error: HTTPException):
        return JSONResponse(APIError(error.status_code, "HTTP_ERROR", str(error.detail)).payload(), status_code=error.status_code)

    @application.exception_handler(Exception)
    async def unexpected_error_handler(_request: Request, error: Exception):
        logger.exception("Unexpected API error", exc_info=error)
        return JSONResponse(APIError(500, "INTERNAL_ERROR", "An unexpected error occurred. Please try again.").payload(), status_code=500)

    @application.get("/health", tags=["health"])
    def health():
        models = application.state.registry
        return {"status": "ok", "models_ready": models.ready, "loaded_bundles": len(models.bundles), "unavailable_bundles": models.unavailable_bundles}

    application.include_router(datasets.router)
    application.include_router(forecasts.router)
    return application


app = create_app()
