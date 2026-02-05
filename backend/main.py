"""FastAPI application entry point."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi import UploadFile, File

from backend.config.settings import LOG_LEVEL, API_HOST, API_PORT
from backend.database.connection import init_db
from backend.database.crud import seed_sample_data
from backend.api.models import ChatRequest, ChatResponse, FileUploadResponse, BulkConfirmRequest
from backend.api.routes.chat import handle_chat
from backend.api.routes.files import handle_file_upload, handle_bulk_confirm, handle_download_employees, get_pending_operations

# FastAPI app
app = FastAPI(title="Employee Management Chatbot API")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup_event():
    """Initialize database and seed data on startup."""
    init_db()
    seed_sample_data()
    print(f"Database initialized and sample data seeded.")
    print(f"Log level: {LOG_LEVEL.upper()} (set LOG_LEVEL env var to change: debug/normal/no)")


@app.get("/")
async def root():
    """Health check endpoint."""
    return {"status": "running", "message": "Employee Management Chatbot API"}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Process a chat message and return response."""
    return await handle_chat(request)


@app.post("/upload-file", response_model=FileUploadResponse)
async def upload_file(file: UploadFile = File(...)):
    """Handle file upload."""
    return await handle_file_upload(file)


@app.post("/confirm-bulk-create")
async def confirm_bulk_create(request: BulkConfirmRequest):
    """Handle user confirmation for bulk employee creation."""
    return await handle_bulk_confirm(request)


@app.get("/pending-operations")
async def pending_operations():
    """Get list of pending bulk operations."""
    return await get_pending_operations()


@app.get("/download-employees")
async def download_employees():
    """Download all employees as an Excel file."""
    return await handle_download_employees()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=API_HOST, port=API_PORT)

