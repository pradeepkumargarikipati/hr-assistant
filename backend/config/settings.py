"""
Application configuration settings.
"""
import os
from dotenv import load_dotenv

load_dotenv()

# Database configuration (PostgreSQL ONLY)
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:pradeep@localhost:5433/employee_db"
)

# Gemini API configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Logging configuration
# Options: debug, normal, no
LOG_LEVEL = os.getenv("LOG_LEVEL", "normal").lower()

# API configuration
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", 8000))