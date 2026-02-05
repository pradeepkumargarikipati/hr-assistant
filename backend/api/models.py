"""Pydantic models for API requests and responses."""
from typing import Optional, List
from pydantic import BaseModel


class ChatRequest(BaseModel):
    message: str
    conversation_history: list = []


class ChatResponse(BaseModel):
    response: str
    data: Optional[dict] = None
    action_performed: Optional[str] = None


class FileUploadResponse(BaseModel):
    success: bool
    is_employee_data: bool
    is_resume: bool = False
    message: str
    requires_confirmation: bool = False
    operation_id: Optional[str] = None
    summary: Optional[str] = None
    employee_count: Optional[int] = None
    preview_data: Optional[List[dict]] = None
    resume_data: Optional[dict] = None
    execution_plan: Optional[str] = None
    error: Optional[str] = None


class BulkConfirmRequest(BaseModel):
    operation_id: str
    confirmed: bool
    user_message: Optional[str] = None