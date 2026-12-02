"""Application errors serialized consistently by FastAPI."""
from typing import Optional
from starlette.exceptions import HTTPException


class APIError(HTTPException):
    def __init__(self, status: int, code: str, message: str, field: Optional[str] = None, details: Optional[dict] = None):
        self.status = status
        self.code = code
        self.message = message
        self.field = field
        self.details = details or {}
        super().__init__(status_code=status, detail=message)

    def payload(self):
        return {"error": {"code": self.code, "message": self.message, "field": self.field, "details": self.details}}
