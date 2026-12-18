
from pydantic import BaseModel, Field
from typing import Any

class ErrorDetail(BaseModel):
    field: str | None = None
    issue: str

class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail] | list[dict[str, Any]] | None = None

class ErrorResponse(BaseModel):
    error: ErrorBody

class Message(BaseModel):
    message: str
