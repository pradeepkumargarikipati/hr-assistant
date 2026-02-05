# Project Structure Overview

## Backend (`backend/`)

### Configuration (`backend/config/`)
- **settings.py**: Centralized configuration (DB path, API keys, logging level)

### Database (`backend/database/`)
- **connection.py**: Database connection management with context manager
- **crud.py**: All CRUD operations (create, read, update, list employees)

### Services (`backend/services/`)
- **gemini_service.py**: Gemini AI integration for chat and file analysis
- **file_processor.py**: File extraction and bulk employee creation

### API (`backend/api/`)
- **models.py**: Pydantic models for request/response validation
- **routes/chat.py**: Chat endpoint handler
- **routes/files.py**: File upload/download endpoint handlers

### Utilities (`backend/utils/`)
- **logging.py**: Logging utilities (debug, info levels)
- **formatters.py**: Employee data formatting functions

### Entry Point
- **main.py**: FastAPI application setup and route registration

## Frontend (`frontend/`)

### Components (`frontend/components/`)
- **chat.py**: Chat message display and input handling
- **file_upload.py**: File upload processing and confirmation dialogs
- **sidebar.py**: Sidebar with file upload, download, and quick commands

### Services (`frontend/services/`)
- **api_client.py**: HTTP client for backend API communication

### Utilities (`frontend/utils/`)
- **formatters.py**: Frontend-specific formatting utilities

### Entry Point
- **app.py**: Main Streamlit application with page config and session state

## Key Improvements

1. **Separation of Concerns**: Each module has a clear, single responsibility
2. **Maintainability**: Code is organized logically and easy to navigate
3. **Testability**: Individual components can be tested independently
4. **Scalability**: Easy to add new features without touching existing code
5. **Reusability**: Components can be reused across the application

## Import Paths

All imports use absolute paths from the project root:
- Backend: `from backend.module import ...`
- Frontend: `from frontend.module import ...`

This ensures imports work correctly when running from the project root directory.

