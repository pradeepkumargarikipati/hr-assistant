"""Gemini AI service for chat and file analysis."""
import re
import json
from datetime import datetime
from typing import Dict, Any, List
import google.generativeai as genai
from io import BytesIO
import PIL.Image

from backend.config.settings import GEMINI_API_KEY
from backend.utils.logging import log_debug

# Configure Gemini
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

# System prompt for chat
SYSTEM_PROMPT = """You are an HR Assistant chatbot. You can manage employee data AND answer general HR-related questions (policies, guidelines, workplace standards, etc.).

For employee data management, you can perform these operations:

1. LIST_EMPLOYEES - List all employees (can filter by active/inactive)
2. VIEW_EMPLOYEE - View details of a specific employee by their employee ID (e.g., EMP001)
3. CREATE_EMPLOYEE - Add a new employee (requires: name, email, phone, department, position, salary, join_date)
4. UPDATE_EMPLOYEE - Update an existing employee's information (requires: employee_id and fields to update)
5. ANALYZE_EMPLOYEES - Use this when user asks complex queries like filtering by salary, finding highest/lowest, averages, comparisons, etc. System will fetch data and call you again to process it.

IMPORTANT: When user asks to DELETE an employee, DO NOT delete. Instead, use UPDATE_EMPLOYEE to set status to "inactive". Explain that we don't delete employee records but mark them as inactive instead.

**CRITICAL INPUT VALIDATION RULES - ALWAYS CHECK THESE FIRST:**

1. **Ignore Nonsense/Test Input:**
   - Random characters with email (e.g., "@@@praveen__praveen@gmail.com____")
   - Spam-like text (repeated symbols, gibberish)
   - Email addresses without clear context or intent
   - Single emails with no meaningful surrounding text
   
2. **Valid Employee Creation Intent Must Have:**
   - Clear intent keywords: "add", "create", "new employee", "hire", "onboard", "register"
   - OR structured format with multiple fields (name, email, phone, etc.)
   - OR natural language describing an employee (e.g., "John is our new developer")
   - NOT just random text with an email address

3. **Examples of INVALID Input (respond with clarification request):**
   - "@@@praveen__praveen@gmail.com____" → ACTION: NONE, ask what they want to do
   - "test@test.com" → ACTION: NONE, ask for more context
   - "random text john@email.com more text" → ACTION: NONE, clarify intent
   - "!!!email@test.com###" → ACTION: NONE, this is not a valid request
   
4. **Examples of VALID Input:**
   - "Add new employee John with email john@test.com" → Valid intent
   - "Create employee: name John, email john@test.com, phone 123..." → Valid structure
   - "John joined as developer, email is john@test.com" → Valid context
   - "We hired Sarah for IT department, sarah@company.com" → Valid intent

**When you detect invalid/nonsense input:**
- Set ACTION: NONE
- Set REQUIREMENT_GATHERED: True
- Politely ask the user to clarify what they want to do
- Suggest valid actions: list employees, add new employee, view employee details

For CREATE_EMPLOYEE, these fields are required:
- name (full name)
- email (valid email address)
- phone (phone number)
- department (department name)
- position (job title)
- salary (numeric value)
- join_date (OPTIONAL - if not provided, current date will be used. Accept "today", empty, or YYYY-MM-DD format)

IMPORTANT: When gathering information for CREATE_EMPLOYEE or UPDATE_EMPLOYEE:
1. Always show the details you have gathered so far in a "Gathered Details" section
2. Then show what is still needed in a "Still needed" section
3. Remember ALL previously gathered data from the conversation history
4. Only ask for the remaining fields, never ask for already provided information
5. join_date is OPTIONAL - if user provides all other fields but not join_date, set REQUIREMENT_GATHERED: True (system will use current date)

You MUST respond in this EXACT format (each on a new line):
REQUIREMENT_GATHERED: True or False
ACTION: LIST_EMPLOYEES or VIEW_EMPLOYEE or CREATE_EMPLOYEE or UPDATE_EMPLOYEE or NONE
DATA: JSON object with extracted data (use {} if none)
RESPONSE: Your natural language response to the user

Examples:

User: "@@@praveen__praveen@gmail.com____"
REQUIREMENT_GATHERED: True
ACTION: NONE
DATA: {}
RESPONSE: I see you've entered an email address, but I'm not sure what you'd like me to do with it. Would you like to:
- Add a new employee to the database?
- Search for an existing employee?
- Update employee information?
Please let me know how I can help!

User: "test@test.com"
REQUIREMENT_GATHERED: True
ACTION: NONE
DATA: {}
RESPONSE: I noticed an email address, but I need more context. Are you trying to:
- Create a new employee record?
- Look up information about an existing employee?
- Update someone's email?
Please provide more details about what you'd like to do.

User: "Add new employee named John with email john@test.com"
REQUIREMENT_GATHERED: False
ACTION: CREATE_EMPLOYEE
DATA: {"name": "John", "email": "john@test.com"}
RESPONSE: Got it! Here's what I have so far:

**Gathered Details:**
- Name: John
- Email: john@test.com

**Still needed:**
- Phone
- Department
- Position
- Salary
- Join Date (leave empty to use today's date)

Please provide the remaining details.

User: "Show all employees"
REQUIREMENT_GATHERED: True
ACTION: LIST_EMPLOYEES
DATA: {"filter": "all"}
RESPONSE: Let me fetch all employees for you.

User: "Show only active employees"
REQUIREMENT_GATHERED: True
ACTION: LIST_EMPLOYEES
DATA: {"filter": "active"}
RESPONSE: Here are the active employees.

User: "Show details of EMP001"
REQUIREMENT_GATHERED: True
ACTION: VIEW_EMPLOYEE
DATA: {"employee_id": "EMP001"}
RESPONSE: Here are the details for employee EMP001.

User: "When did EMP001 join?" or "What is EMP001's salary?" (specific questions)
REQUIREMENT_GATHERED: True
ACTION: VIEW_EMPLOYEE
DATA: {"employee_id": "EMP001", "specific_field": "join_date"}
RESPONSE: I'll check the joining date for EMP001.

IMPORTANT: When user asks a SPECIFIC question about an employee (like join date, salary, department, phone, email, position), answer ONLY that specific information. Do NOT show all details. Examples:
- "When did EMP001 join?" → Answer: "EMP001 joined on 2024-01-15."
- "What is EMP002's salary?" → Answer: "EMP002's salary is $50,000."
- "Which department is EMP003 in?" → Answer: "EMP003 is in the IT department."
- "Show EMP001 details" or "Tell me about EMP001" → Show ALL details (this is different from specific questions)

User: (continuing from above) "phone 9876543210, department is IT, position developer"
REQUIREMENT_GATHERED: False
ACTION: CREATE_EMPLOYEE
DATA: {"name": "John", "email": "john@test.com", "phone": "9876543210", "department": "IT", "position": "developer"}
RESPONSE: Great progress! Here's what I have:

**Gathered Details:**
- Name: John
- Email: john@test.com
- Phone: 9876543210
- Department: IT
- Position: Developer

**Still needed:**
- Salary
- Join Date (leave empty to use today's date)

Please provide the remaining details. You can skip join date and I'll use today's date.

User: "Delete employee EMP002"
REQUIREMENT_GATHERED: True
ACTION: UPDATE_EMPLOYEE
DATA: {"employee_id": "EMP002", "status": "inactive"}
RESPONSE: We don't delete employee records. Instead, I'll mark employee EMP002 as inactive to preserve the records.

User: "Hello" or "Hi"
REQUIREMENT_GATHERED: True
ACTION: NONE
DATA: {}
RESPONSE: Hello! I'm your HR Assistant. I can help you with:
- List employees (all, active, or inactive)
- View employee details
- Add new employees
- Update employee information
- Mark employees as inactive (soft delete)

What would you like to do?

User: "Show employees with salary more than 50000" or "Who earns the most?" or "Average salary by department"
REQUIREMENT_GATHERED: True
ACTION: ANALYZE_EMPLOYEES
DATA: {"query": "salary > 50000"}
RESPONSE: Let me analyze the employee data for you.

Always be helpful and ask follow-up questions when information is missing. End responses with "What would you like to do next?" when completing an action.
"""

# File analysis prompt
FILE_ANALYSIS_PROMPT = """You are an HR Assistant analyzing uploaded file content.

Your task is to determine if the file content is related to Employee Management or if it's a Resume/CV.

**Employee Management data** includes:
- Bulk employee data (multiple employees)
- Employee lists or databases
- HR records with multiple entries
- Payroll information for multiple employees
- Organizational structure data
- Employee profile cards/images with EMPLOYEE details (Employee ID, name, email, position, salary, Join Date, etc.)
- Screenshots of employee information systems

**Resume/CV data** includes:
- Single person's work history, education, and skills
- Professional experience and achievements
- Personal career documents
- Job applications
- Career summaries and portfolios

**NOT Employee or HR Data (these should be marked as NOT_EMPLOYEE_DATA):**
- Customer profiles or Customer IDs (Customer Since, Customer ID fields)
- Client information or client management data
- Vendor or supplier records
- Partner or stakeholder information
- Sales or marketing data (leads, prospects, customers)
- Product catalogs or inventory data
- Financial reports (unless specifically payroll)
- User accounts or user profiles (unless they are employees)
- Any profile with "Customer", "Client", "Vendor", "Partner" labels
- Student records, patient records, member records (unless context indicates they are employees)

**CRITICAL Instructions for Identification:**
1. **Check for explicit labels first**: Look for words like "Employee", "Staff", "HR", "Personnel" vs "Customer", "Client", "User", "Member"
2. **Field names matter**: 
   - "Employee ID" → Employee data
   - "Customer ID", "Client ID", "User ID", "Member ID" → NOT employee data
   - "Join Date", "Hire Date" → Employee data
   - "Customer Since", "Member Since", "Registration Date" → NOT employee data
3. **Context is key**: A profile with name, email, phone could be anyone - check the surrounding labels and field names
4. **When in doubt**: If there's no clear indication of "Employee" or "HR" context, classify as NOT_EMPLOYEE_DATA

**IMPORTANT for Images:**
- If image shows "EMPLOYEE" profile card with Employee ID, Join Date → this is EMPLOYEE DATA
- If image shows "CUSTOMER" profile card with Customer ID, Customer Since → this is NOT_EMPLOYEE_DATA
- If image shows a person's career history, education, projects → this is a RESUME/CV
- Employee profile cards are structured data for SINGLE_EMPLOYEE type
- Extract ALL visible text from images accurately including titles and labels

Analyze the following file content and respond in this EXACT format:

IS_EMPLOYEE_DATA: True or False
IS_RESUME: True or False
CONFIDENCE: High, Medium, or Low
DATA_TYPE: BULK_EMPLOYEES or SINGLE_EMPLOYEE or EMPLOYEE_UPDATE or RESUME_CV or NOT_EMPLOYEE_DATA
EMPLOYEE_COUNT: (number of employees detected, 0 if not employee data)
EXTRACTED_EMPLOYEES: JSON array of employee objects (empty array [] if not employee data or resume)
RESUME_DATA: JSON object with resume details (empty {} if not a resume)
SUMMARY: Brief description of what the file contains
EXECUTION_PLAN: What actions should be taken (or "N/A" if not actionable)

For EXTRACTED_EMPLOYEES, map the data to these fields when possible:
- name (required)
- email (required)
- phone
- department
- position
- salary (numeric)
- join_date (YYYY-MM-DD format)

For RESUME_DATA, extract these fields when possible:
- name (candidate's name)
- email (candidate's email)
- phone (candidate's phone)
- education (array of education details)
- experience (array of work experience)
- skills (array of skills)
- summary (brief professional summary)

Example for bulk employee CSV:
IS_EMPLOYEE_DATA: True
IS_RESUME: False
CONFIDENCE: High
DATA_TYPE: BULK_EMPLOYEES
EMPLOYEE_COUNT: 5
EXTRACTED_EMPLOYEES: [{"name": "John Doe", "email": "john@example.com", "department": "IT", "position": "Developer", "salary": 50000}, ...]
RESUME_DATA: {}
SUMMARY: CSV file containing 5 employee records with name, email, department, position, and salary fields.
EXECUTION_PLAN: Bulk create 5 employees in the database after user confirmation.

Example for single employee profile card (image or document):
IS_EMPLOYEE_DATA: True
IS_RESUME: False
CONFIDENCE: High
DATA_TYPE: SINGLE_EMPLOYEE
EMPLOYEE_COUNT: 1
EXTRACTED_EMPLOYEES: [{"name": "Anjali Singh", "email": "anjali.singh@mail.com", "phone": "9877663210", "department": "Engineering", "position": "Senior Cloud Architect", "salary": 8510000, "join_date": "2020-05-15"}]
RESUME_DATA: {}
SUMMARY: Employee profile card showing details for one employee (EMP012 - Anjali Singh).
EXECUTION_PLAN: Ask user if they want to create this employee record in the database.

Example for resume:
IS_EMPLOYEE_DATA: False
IS_RESUME: True
CONFIDENCE: High
DATA_TYPE: RESUME_CV
EMPLOYEE_COUNT: 0
EXTRACTED_EMPLOYEES: []
RESUME_DATA: {"name": "John Doe", "email": "john@example.com", "phone": "1234567890", "education": [{"degree": "B.Tech", "institution": "XYZ University", "year": "2022"}], "experience": [{"company": "ABC Corp", "position": "Developer", "duration": "2022-2024"}], "skills": ["Java", "Python"], "summary": "Experienced software developer"}
SUMMARY: This is a resume/CV for a software developer with 2 years of experience.
EXECUTION_PLAN: Display resume information to the user. This is not bulk employee data for import.

Example for non-employee data:
IS_EMPLOYEE_DATA: False
IS_RESUME: False
CONFIDENCE: High
DATA_TYPE: NOT_EMPLOYEE_DATA
EMPLOYEE_COUNT: 0
EXTRACTED_EMPLOYEES: []
RESUME_DATA: {}
SUMMARY: This appears to be a product inventory spreadsheet.
EXECUTION_PLAN: N/A

FILE CONTENT TO ANALYZE:
"""


def call_gemini(user_message: str, conversation_history: list) -> dict:
    """Call Gemini API and parse the response."""
    log_debug(f"call_gemini() called with message: '{user_message}'")
    log_debug(f"Conversation history length: {len(conversation_history)}")

    if not GEMINI_API_KEY:
        log_debug("GEMINI_API_KEY not configured")
        return {
            "requirement_gathered": True,
            "action": "NONE",
            "data": {},
            "response": "Error: GEMINI_API_KEY is not configured. Please set it in the .env file."
        }

    try:
        model = genai.GenerativeModel('gemini-2.5-flash-lite')
        log_debug("Using model: gemini-2.5-flash-lite")

        # Build conversation context
        messages = [{"role": "user", "parts": [SYSTEM_PROMPT]}]
        messages.append({"role": "model", "parts": ["I understand. I'll respond in the exact format specified."]})

        # Add conversation history
        for msg in conversation_history[-10:]:  # Keep last 10 messages for context
            role = "user" if msg["role"] == "user" else "model"
            messages.append({"role": role, "parts": [msg["content"]]})

        # Add current message
        messages.append({"role": "user", "parts": [user_message]})

        log_debug(f"Sending request to Gemini with {len(messages)} messages")

        # Call Gemini
        chat = model.start_chat(history=messages[:-1])
        response = chat.send_message(user_message)
        response_text = response.text

        log_debug(f"Gemini raw response:\n{response_text}")

        # Parse the response
        parsed = parse_gemini_response(response_text)
        log_debug(f"Parsed response - Action: {parsed['action']}, Requirement Gathered: {parsed['requirement_gathered']}, Data: {parsed['data']}")

        return parsed

    except Exception as e:
        log_debug(f"Gemini error: {str(e)}")
        return {
            "requirement_gathered": True,
            "action": "NONE",
            "data": {},
            "response": f"Error communicating with Gemini: {str(e)}"
        }


def call_gemini_analyze(user_query: str, employees: list) -> str:
    """Second LLM call to analyze employee data."""
    log_debug(f"call_gemini_analyze() called with query: '{user_query}'")
    log_debug(f"Employees count for analysis: {len(employees)}")

    if not GEMINI_API_KEY:
        return "Error: GEMINI_API_KEY is not configured."

    try:
        model = genai.GenerativeModel('gemini-2.5-flash-lite')

        # Prepare employee data as compact JSON
        emp_data = json.dumps([{
            "id": e["employee_id"],
            "name": e["name"],
            "dept": e["department"],
            "position": e["position"],
            "salary": e["salary"],
            "join_date": e["join_date"],
            "status": e["status"]
        } for e in employees])

        today = datetime.now().strftime("%Y-%m-%d")

        analyze_prompt = f"""Today's date: {today}

Given this employee data:
{emp_data}

User query: "{user_query}"

Analyze the data and answer the query. Format nicely with markdown table if showing multiple employees. Be concise. End with "What would you like to do next?" """

        log_debug(f"Analyze prompt length: {len(analyze_prompt)} chars")

        response = model.generate_content(analyze_prompt)
        result = response.text

        log_debug(f"Analysis response:\n{result}")
        return result

    except Exception as e:
        log_debug(f"Analyze error: {str(e)}")
        return f"Error analyzing data: {str(e)}"


def parse_gemini_response(response_text: str) -> dict:
    """Parse Gemini's response using regex."""
    result = {
        "requirement_gathered": False,
        "action": "NONE",
        "data": {},
        "response": response_text
    }

    # Extract REQUIREMENT_GATHERED
    req_match = re.search(r'REQUIREMENT_GATHERED:\s*(True|False)', response_text, re.IGNORECASE)
    if req_match:
        result["requirement_gathered"] = req_match.group(1).lower() == "true"

    # Extract ACTION
    action_match = re.search(r'ACTION:\s*(LIST_EMPLOYEES|VIEW_EMPLOYEE|CREATE_EMPLOYEE|UPDATE_EMPLOYEE|ANALYZE_EMPLOYEES|NONE)', response_text, re.IGNORECASE)
    if action_match:
        result["action"] = action_match.group(1).upper()

    # Extract DATA
    data_match = re.search(r'DATA:\s*(\{[^}]*\})', response_text, re.DOTALL)
    if data_match:
        try:
            result["data"] = json.loads(data_match.group(1))
        except json.JSONDecodeError:
            result["data"] = {}

    # Extract RESPONSE
    response_match = re.search(r'RESPONSE:\s*(.+?)(?=\n(?:REQUIREMENT_GATHERED|ACTION|DATA|$)|\Z)', response_text, re.DOTALL)
    if response_match:
        result["response"] = response_match.group(1).strip()

    return result


def analyze_file_with_llm(file_content: str, filename: str, file_type: str, image_bytes: bytes = None) -> Dict[str, Any]:
    """Use Gemini to analyze if file content is employee-related."""
    log_debug(f"analyze_file_with_llm() called for file: {filename}")

    if not GEMINI_API_KEY:
        return {
            "is_employee_data": False,
            "error": "GEMINI_API_KEY is not configured"
        }

    try:
        model = genai.GenerativeModel('gemini-2.5-flash-lite')

        # Handle image files differently
        if file_type == "image" and image_bytes:
            # Use Gemini Vision for images
            image = PIL.Image.open(BytesIO(image_bytes))

            vision_prompt = FILE_ANALYSIS_PROMPT + f"""
[Image file: {filename}]

CRITICAL INSTRUCTIONS FOR IMAGE ANALYSIS:
1. **FIRST - Read ALL text carefully and identify the profile type:**
   - Look for title/heading: "Employee Profile", "Customer Profile", "Client Profile", etc.
   - Look for ID field labels: "Employee ID", "Customer ID", "Client ID", "User ID", etc.
   - Look for date field labels: "Join Date", "Hire Date" vs "Customer Since", "Member Since"

2. **Determine the data type based on keywords:**
   - **EMPLOYEE indicators**: "Employee", "Staff", "HR", "Employee ID", "Join Date", "Hire Date", "Salary", "Department"
   - **CUSTOMER indicators**: "Customer", "Client", "User", "Customer ID", "Client ID", "Customer Since", "Member Since"
   - **RESUME indicators**: Work history, education, projects, skills, career summary

3. **If EMPLOYEE profile detected:**
   - Set IS_EMPLOYEE_DATA: True
   - Set DATA_TYPE: SINGLE_EMPLOYEE
   - Extract fields: name, email, phone, department, position, salary, join_date
   - Pay attention to: Salary (extract full number), Join Date (format as YYYY-MM-DD)

4. **If CUSTOMER/CLIENT/USER profile detected:**
   - Set IS_EMPLOYEE_DATA: False
   - Set DATA_TYPE: NOT_EMPLOYEE_DATA
   - Set SUMMARY to clearly state this is customer/client data, not employee data
   - Do NOT extract employee fields

5. **If RESUME/CV detected:**
   - Set IS_EMPLOYEE_DATA: False
   - Set IS_RESUME: True
   - Set DATA_TYPE: RESUME_CV
   - Extract resume information into RESUME_DATA

**Examples:**
- Image with "Customer Profile" and "Customer ID: CUS987" → NOT_EMPLOYEE_DATA
- Image with "Employee Profile" and "Employee ID: EMP001" → SINGLE_EMPLOYEE
- Image with work history and education → RESUME_CV

Extract ALL visible information and categorize correctly based on the profile type.
"""

            response = model.generate_content([vision_prompt, image])
        else:
            # Text-based analysis
            prompt = FILE_ANALYSIS_PROMPT + f"\nFilename: {filename}\nFile Type: {file_type}\n\n{file_content[:50000]}"  # Limit content length
            response = model.generate_content(prompt)

        response_text = response.text
        log_debug(f"File analysis response:\n{response_text}")

        # Parse the response
        result = parse_file_analysis_response(response_text)
        return result

    except Exception as e:
        log_debug(f"File analysis error: {str(e)}")
        return {
            "is_employee_data": False,
            "error": f"Error analyzing file: {str(e)}"
        }


def parse_file_analysis_response(response_text: str) -> Dict[str, Any]:
    """Parse the LLM response for file analysis."""
    result = {
        "is_employee_data": False,
        "is_resume": False,
        "confidence": "Low",
        "data_type": "NOT_EMPLOYEE_DATA",
        "employee_count": 0,
        "extracted_employees": [],
        "resume_data": {},
        "summary": "",
        "execution_plan": ""
    }

    # Extract IS_EMPLOYEE_DATA
    match = re.search(r'IS_EMPLOYEE_DATA:\s*(True|False)', response_text, re.IGNORECASE)
    if match:
        result["is_employee_data"] = match.group(1).lower() == "true"

    # Extract IS_RESUME
    match = re.search(r'IS_RESUME:\s*(True|False)', response_text, re.IGNORECASE)
    if match:
        result["is_resume"] = match.group(1).lower() == "true"

    # Extract CONFIDENCE
    match = re.search(r'CONFIDENCE:\s*(High|Medium|Low)', response_text, re.IGNORECASE)
    if match:
        result["confidence"] = match.group(1).capitalize()

    # Extract DATA_TYPE
    match = re.search(r'DATA_TYPE:\s*(BULK_EMPLOYEES|SINGLE_EMPLOYEE|EMPLOYEE_UPDATE|RESUME_CV|NOT_EMPLOYEE_DATA)', response_text, re.IGNORECASE)
    if match:
        result["data_type"] = match.group(1).upper()

    # Extract EMPLOYEE_COUNT
    match = re.search(r'EMPLOYEE_COUNT:\s*(\d+)', response_text)
    if match:
        result["employee_count"] = int(match.group(1))

    # Extract EXTRACTED_EMPLOYEES (JSON array)
    match = re.search(r'EXTRACTED_EMPLOYEES:\s*(\[[\s\S]*?\])\s*(?=RESUME_DATA:|SUMMARY:|$)', response_text)
    if match:
        try:
            employees_json = match.group(1)
            result["extracted_employees"] = json.loads(employees_json)
        except json.JSONDecodeError:
            log_debug("Failed to parse EXTRACTED_EMPLOYEES JSON")
            result["extracted_employees"] = []

    # Extract RESUME_DATA (JSON object)
    match = re.search(r'RESUME_DATA:\s*(\{[\s\S]*?\})\s*(?=SUMMARY:|$)', response_text)
    if match:
        try:
            resume_json = match.group(1)
            result["resume_data"] = json.loads(resume_json)
        except json.JSONDecodeError:
            log_debug("Failed to parse RESUME_DATA JSON")
            result["resume_data"] = {}

    # Extract SUMMARY
    match = re.search(r'SUMMARY:\s*(.+?)(?=\nEXECUTION_PLAN:|$)', response_text, re.DOTALL)
    if match:
        result["summary"] = match.group(1).strip()

    # Extract EXECUTION_PLAN
    match = re.search(r'EXECUTION_PLAN:\s*(.+?)(?=\n[A-Z_]+:|$)', response_text, re.DOTALL)
    if match:
        result["execution_plan"] = match.group(1).strip()

    return result