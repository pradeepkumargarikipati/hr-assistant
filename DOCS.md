# HR Assistant Chatbot

---

## 1. PROJECT OVERVIEW (Elevator Pitch)

**"I developed an intelligent HR Assistant Chatbot that combines conversational AI with employee management capabilities. The system allows HR personnel to manage employee data through natural language conversations and file uploads, leveraging Google's Gemini AI for intelligent processing."**

### Key Highlights:
- **Full-stack application** with FastAPI backend and Streamlit frontend
- **AI-powered** using Google Gemini 2.5 Flash for natural language understanding
- **Multi-format file processing** (Excel, PDF, DOCX, Images)
- **PostgreSQL database** for persistent employee data storage
- **RESTful API architecture** with modular design
- **Intelligent validation** to prevent spam/invalid inputs
- **Bulk operations** with confirmation workflows

---

## 2. TECHNICAL ARCHITECTURE

### 2.1 Technology Stack

**Backend:**
- **FastAPI** - Modern async Python web framework
- **PostgreSQL** - Relational database for employee data
- **Google Gemini AI** (gemini-2.5-flash-lite) - LLM for NLP
- **psycopg2** - PostgreSQL database adapter
- **python-dotenv** - Environment configuration

**Frontend:**
- **Streamlit** - Rapid UI development
- **Requests** - HTTP client for API calls

**File Processing:**
- **openpyxl** - Excel file handling
- **PyPDF2** - PDF text extraction
- **python-docx** - Word document processing
- **Pillow** - Image processing and OCR

### 2.2 System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Streamlit Frontend                       │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │ Chat UI      │  │ File Upload  │  │ Sidebar      │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
└────────────────────────┬────────────────────────────────────┘
                         │ HTTP/REST API
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                      FastAPI Backend                         │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ API Routes Layer                                     │   │
│  │  • /chat - Chat message processing                   │   │
│  │  • /upload-file - File upload handling               │   │
│  │  • /confirm-bulk-create - Bulk confirmations        │   │
│  │  • /download-employees - Export to Excel            │   │
│  └──────────────────────────────────────────────────────┘   │
│                         │                                    │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ Services Layer                                       │   │
│  │  • Gemini Service - AI processing                    │   │
│  │  • File Processor - Multi-format file handling      │   │
│  └──────────────────────────────────────────────────────┘   │
│                         │                                    │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ Database Layer (CRUD Operations)                     │   │
│  │  • Create Employee, Update, List, View, Analyze     │   │
│  └──────────────────────────────────────────────────────┘   │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
              ┌─────────────────────┐
              │  PostgreSQL DB      │
              │  (employees table)  │
              └─────────────────────┘
```

### 2.3 Database Schema

```sql
CREATE TABLE employees (
    id SERIAL PRIMARY KEY,
    employee_id VARCHAR(10) UNIQUE,
    name VARCHAR(100),
    email VARCHAR(100) UNIQUE,
    phone VARCHAR(20),
    department VARCHAR(50),
    position VARCHAR(50),
    salary NUMERIC(10,2),
    join_date DATE,
    status VARCHAR(20) DEFAULT 'active',
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);
```

---

## 3. CORE FEATURES & IMPLEMENTATION

### 3.1 Conversational Employee Management

**How it works:**
1. User sends natural language query (e.g., "Add a new developer")
2. Backend sends query + conversation history to Gemini AI
3. AI analyzes intent and extracts structured data
4. System performs appropriate database operation
5. Response sent back with natural language explanation

**Supported Operations:**
- **LIST_EMPLOYEES** - Filter by active/inactive/all
- **VIEW_EMPLOYEE** - Get specific employee details
- **CREATE_EMPLOYEE** - Add new employee with validation
- **UPDATE_EMPLOYEE** - Modify existing employee
- **ANALYZE_EMPLOYEES** - Complex queries (salary analysis, filtering)

**Example Flow:**
```python
User: "Add new employee John"
AI Response:
  REQUIREMENT_GATHERED: False
  ACTION: CREATE_EMPLOYEE
  DATA: {"name": "John"}
  RESPONSE: "I need more details - phone, email, department..."

User: "email john@company.com, phone 9876543210"
AI Response:
  REQUIREMENT_GATHERED: False
  ACTION: CREATE_EMPLOYEE
  DATA: {"name": "John", "email": "...", "phone": "..."}
  RESPONSE: "Still need department, position, salary..."
```

### 3.2 Intelligent File Processing

**Multi-format Support:**

1. **Excel Files (.xlsx)**
   - Extracts employee data from structured tables
   - Validates required fields (name, email, phone, etc.)
   - Handles bulk employee creation

2. **PDF Files**
   - Text extraction using PyPDF2
   - Detects employee profiles or resumes
   - Categorizes as employee data vs other content

3. **Word Documents (.docx)**
   - Processes structured employee information
   - Extracts tabular data if present

4. **Images (PNG, JPG)**
   - **OCR + Vision AI** using Gemini Vision
   - Reads employee ID cards, profile screenshots
   - Distinguishes employee vs customer profiles

**Workflow:**
```
File Upload → File Type Detection → Content Extraction
                                              ↓
                              Gemini AI Analysis (LLM)
                                              ↓
                        Classification (Employee/Resume/Other)
                                              ↓
                              Data Extraction (if employee)
                                              ↓
                            Validation & Deduplication
                                              ↓
                         Pending Confirmation (if bulk)
                                              ↓
                            Database Insertion
```

### 3.3 Spam & Invalid Input Prevention

**Challenge:** Users might enter random text, emails, or spam.

**Solution:**
- AI trained to detect nonsense patterns
- Requires clear intent keywords ("add", "create", "hire")
- Validates email + context together
- Rejects standalone emails without context

**Example:**
```
Input: "@@@praveen__praveen@gmail.com____"
AI: Detects spam → Asks for clarification

Input: "Add John with email john@test.com"
AI: Valid intent → Proceeds with employee creation
```

### 3.4 Bulk Operations with Confirmation

**Problem:** Accidental bulk imports can corrupt data.

**Solution:**
1. File analyzed → Extract all employees
2. Show preview with count
3. User confirms via dialog box
4. Only then insert into database
5. Session-based pending operations

---

## 4. CODE WALKTHROUGH (Key Components)

### 4.1 Gemini Integration (gemini_service.py)

```python
def chat_with_gemini(user_query: str, conversation_history: list) -> dict:
    # Build context with system prompt + chat history
    model = genai.GenerativeModel('gemini-2.5-flash-lite')
    
    # Send to Gemini with structured format requirement
    response = model.generate_content([SYSTEM_PROMPT, history, user_query])
    
    # Parse response using regex
    parsed = parse_gemini_response(response.text)
    
    return {
        "requirement_gathered": bool,
        "action": "CREATE_EMPLOYEE | LIST_EMPLOYEES | ...",
        "data": {...},
        "response": "Natural language reply"
    }
```

**Why regex parsing?**
- Gemini outputs structured text, not JSON
- More reliable than JSON parsing for LLM outputs
- Handles slight variations in formatting

### 4.2 File Processing (file_processor.py)

```python
def process_file(file_bytes, filename):
    # Detect file type
    file_type = detect_file_type(filename)
    
    # Extract content based on type
    if file_type == "excel":
        content = extract_excel(file_bytes)
    elif file_type == "pdf":
        content = extract_pdf(file_bytes)
    elif file_type == "image":
        content = extract_image_text(file_bytes)
    
    # Send to Gemini for analysis
    analysis = analyze_file_with_llm(content, filename, file_type)
    
    return analysis  # Contains extracted employees
```

### 4.3 Database CRUD (crud.py)

```python
def create_employee(data: dict) -> dict:
    employee_id = get_next_employee_id()  # Auto-increment EMP001, EMP002...
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO employees (employee_id, name, email, ...)
            VALUES (%s, %s, %s, ...)
        """, (employee_id, data["name"], data["email"], ...))
        
        conn.commit()
        return {"employee_id": employee_id, "status": "created"}
```

### 4.4 API Route (chat.py)

```python
async def handle_chat(request: ChatRequest):
    # Get AI response
    ai_result = chat_with_gemini(request.message, request.history)
    
    # Execute database action
    if ai_result["action"] == "CREATE_EMPLOYEE":
        if ai_result["requirement_gathered"]:
            db_result = create_employee(ai_result["data"])
            return ChatResponse(
                message=ai_result["response"],
                data=db_result
            )
    
    return ChatResponse(message=ai_result["response"])
```

---

