# HR Assistant Chatbot - Modular Structure

This project has been modularized into separate frontend and backend components.

## Project Structure

```
.
├── backend/                 # FastAPI backend
│   ├── main.py             # FastAPI app entry point
│   ├── config/             # Configuration
│   │   └── settings.py     # App settings and environment variables
│   ├── database/           # Database layer
│   │   ├── connection.py   # DB connection management
│   │   └── crud.py         # CRUD operations
│   ├── services/           # Business logic services
│   │   ├── gemini_service.py    # Gemini AI integration
│   │   └── file_processor.py   # File processing logic
│   ├── api/                # API layer
│   │   ├── models.py       # Pydantic models
│   │   └── routes/         # API route handlers
│   │       ├── chat.py     # Chat endpoints
│   │       └── files.py    # File upload/download endpoints
│   └── utils/              # Utilities
│       ├── logging.py      # Logging utilities
│       └── formatters.py   # Formatting utilities
│
├── frontend/               # Streamlit frontend
│   ├── app.py             # Main Streamlit app
│   ├── components/        # UI components
│   │   ├── chat.py        # Chat UI component
│   │   ├── file_upload.py # File upload component
│   │   └── sidebar.py     # Sidebar component
│   ├── services/          # Frontend services
│   │   └── api_client.py  # API client for backend communication
│   └── utils/             # Frontend utilities
│       └── formatters.py  # Formatting utilities
│
├── main.py                # Old monolithic backend (kept for reference)
├── streamlit_app.py       # Old monolithic frontend (kept for reference)
├── requirements.txt       # Python dependencies
└── employee_db           # postgres database
```

## Running the Application

### Backend (FastAPI)

```bash
# Option 1: Run the new modular backend
cd backend
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Option 2: Run from project root
python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend (Streamlit)

```bash
# Option 1: Run the new modular frontend
cd frontend
streamlit run app.py

# Option 2: Run from project root
streamlit run frontend/app.py
```

## Environment Variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key_here
LOG_LEVEL=normal  # Options: debug, normal, no
DB_PATH=employees.db
API_HOST=0.0.0.0
API_PORT=8000
```

## Migration Notes

- The old `main.py` and `streamlit_app.py` files are kept for reference
- The new modular structure separates concerns:
  - **Backend**: Database, services, API routes
  - **Frontend**: UI components, API client, utilities
- All functionality remains the same, just better organized

## Benefits of Modular Structure

1. **Separation of Concerns**: Each module has a single responsibility
2. **Maintainability**: Easier to find and modify code
3. **Testability**: Individual components can be tested in isolation
4. **Scalability**: Easy to add new features or services
5. **Reusability**: Components can be reused across different parts of the application

