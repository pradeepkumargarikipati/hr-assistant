"""Chat API routes."""
from datetime import datetime
from fastapi import HTTPException
import psycopg2
import re

from backend.api.models import ChatRequest, ChatResponse
from backend.services.gemini_service import call_gemini, call_gemini_analyze
from backend.database.crud import list_employees, view_employee, create_employee, update_employee
from backend.utils.logging import log_debug, log_info
from backend.utils.formatters import format_employee_table, format_employee_details


def is_valid_employee_creation_input(message: str, extracted_data: dict) -> bool:
    """
    Validate if user input is a genuine employee creation request.
    Returns False for spam, nonsense, or test inputs.
    
    Args:
        message: The user's original message
        extracted_data: Data extracted by the AI
    
    Returns:
        bool: True if valid, False if spam/nonsense
    """
    message_lower = message.lower().strip()
    
    # Check 1: Detect spam/nonsense patterns
    spam_patterns = [
        r'^[@#$%^&*!]+.*[@#$%^&*!]+$',  # Surrounded by special chars
        r'^[_\-@\.]+$',  # Only special characters
        r'(@{3,}|_{3,}|\.{3,})',  # Repeated special chars (3 or more)
    ]
    
    for pattern in spam_patterns:
        if re.search(pattern, message):
            log_debug(f"VALIDATION: Detected spam pattern: {pattern}")
            return False
    
    # Check 2: Message must have meaningful content (not just email)
    # Remove email addresses and check what's left
    message_without_email = re.sub(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', '', message_lower)
    message_without_email = re.sub(r'[@_\-\.]+', '', message_without_email).strip()
    
    # If less than 3 characters remain after removing email, it's likely just an email
    if len(message_without_email) < 3:
        log_debug(f"VALIDATION: Message contains mostly just email, no context")
        return False
    
    # Check 3: Must have clear intent keywords OR structured data
    intent_keywords = [
        'add', 'create', 'new', 'hire', 'onboard', 'register', 'join', 
        'employee', 'staff', 'member', 'person', 'worker'
    ]
    
    # Count how many fields we have
    fields_present = sum([
        1 for key in ['name', 'email', 'phone', 'department', 'position', 'salary']
        if extracted_data.get(key)
    ])
    
    has_intent = any(keyword in message_lower for keyword in intent_keywords)
    has_structured_data = fields_present >= 3  # At least 3 fields = structured input
    
    if not has_intent and not has_structured_data:
        log_debug(f"VALIDATION: No clear intent (fields: {fields_present})")
        return False
    
    # Check 4: Name validation - should not be suspicious
    name = extracted_data.get('name', '')
    if name:
        # Name should not be mostly special characters
        alpha_chars = sum(c.isalpha() for c in name)
        if alpha_chars < len(name) * 0.5:  # Less than 50% alphabetic
            log_debug(f"VALIDATION: Suspicious name: {name}")
            return False
        
        # Name should not be extremely short (single letter) unless it's a valid case
        if len(name.strip()) == 1:
            log_debug(f"VALIDATION: Name too short: {name}")
            return False
    
    log_debug(f"VALIDATION: Input is valid (intent={has_intent}, fields={fields_present})")
    return True


async def handle_chat(request: ChatRequest) -> ChatResponse:
    """Process a chat message and return response."""
    user_message = request.message
    conversation_history = request.conversation_history

    log_debug("=" * 50)
    log_debug(f"/chat endpoint called")
    log_debug(f"User message: '{user_message}'")

    # Call Gemini to understand intent
    parsed = call_gemini(user_message, conversation_history)

    response_text = parsed["response"]
    action_performed = None
    result_data = None

    # Execute action if requirements are gathered
    if parsed["requirement_gathered"] and parsed["action"] != "NONE":
        log_debug(f"Executing action: {parsed['action']}")
        action = parsed["action"]
        data = parsed["data"]

        try:
            if action == "LIST_EMPLOYEES":
                filter_status = data.get("filter", "all")
                employees = list_employees(filter_status)
                result_data = {"employees": employees, "count": len(employees)}

                # Format employee list for display
                if employees:
                    active_emps = [e for e in employees if e["status"] == "active"]
                    inactive_emps = [e for e in employees if e["status"] == "inactive"]

                    formatted = ""
                    if filter_status == "all":
                        if active_emps:
                            formatted += "\n**Active Employees:**\n"
                            formatted += format_employee_table(active_emps)
                        if inactive_emps:
                            formatted += "\n\n**Inactive Employees:**\n"
                            formatted += format_employee_table(inactive_emps)
                    else:
                        formatted = format_employee_table(employees)

                    response_text = f"{parsed['response']}\n{formatted}\n\nWhat would you like to do next?"
                else:
                    response_text = "No employees found.\n\nWhat would you like to do next?"

                action_performed = "LIST_EMPLOYEES"

            elif action == "VIEW_EMPLOYEE":
                employee_id = data.get("employee_id", "").upper()
                specific_field = data.get("specific_field")
                employee = view_employee(employee_id)

                if employee:
                    result_data = {"employee": employee}

                    # Check if asking for specific field
                    if specific_field:
                        field_value = employee.get(specific_field)
                        field_labels = {
                            "join_date": "joined on",
                            "salary": "salary is",
                            "department": "is in the",
                            "position": "position is",
                            "email": "email is",
                            "phone": "phone number is",
                            "status": "status is",
                            "name": "name is"
                        }
                        label = field_labels.get(specific_field, "is")

                        if specific_field == "salary":
                            response_text = f"{employee['name']} ({employee_id}) {label} ${field_value:,.2f}.\n\nWhat would you like to do next?"
                        elif specific_field == "department":
                            response_text = f"{employee['name']} ({employee_id}) {label} {field_value} department.\n\nWhat would you like to do next?"
                        elif specific_field == "join_date":
                            response_text = f"{employee['name']} ({employee_id}) {label} {field_value}.\n\nWhat would you like to do next?"
                        else:
                            response_text = f"{employee['name']} ({employee_id}) {label} {field_value}.\n\nWhat would you like to do next?"
                    else:
                        formatted = format_employee_details(employee)
                        response_text = f"**Employee Details:**\n{formatted}\n\nWhat would you like to do next?"
                else:
                    response_text = f"Employee with ID '{employee_id}' not found.\n\nWhat would you like to do next?"

                action_performed = "VIEW_EMPLOYEE"

            elif action == "CREATE_EMPLOYEE":
                # Production-level validation: Check if input is genuine
                if not is_valid_employee_creation_input(user_message, data):
                    log_info(f"VALIDATION FAILED: Rejected suspicious input - '{user_message}'")
                    response_text = (
                        "I noticed you entered some text with an email address, but I'm not sure what you'd like me to do. "
                        "Could you please clarify?\n\n"
                        "If you want to **add a new employee**, please provide:\n"
                        "- A clear statement like 'Add new employee' or 'Create employee'\n"
                        "- Employee details: name, email, phone, department, position, salary\n\n"
                        "Or you can ask me to:\n"
                        "- List all employees\n"
                        "- View specific employee details\n"
                        "- Update employee information\n\n"
                        "What would you like to do?"
                    )
                    action_performed = "VALIDATION_REJECTED"
                else:
                    # Handle "today" or missing join_date - use current date
                    if not data.get("join_date") or data.get("join_date", "").lower() in ["today", ""]:
                        data["join_date"] = datetime.now().strftime("%Y-%m-%d")

                    try:
                        employee = create_employee(data)
                        result_data = {"employee": employee}
                        formatted = format_employee_details(employee)
                        response_text = f"**Employee created successfully!**\n{formatted}\n\nWhat would you like to do next?"
                        action_performed = "CREATE_EMPLOYEE"
                    except psycopg2.IntegrityError as e:
                        if "email" in str(e):
                            response_text = f"**Error:** An employee with email '{data.get('email')}' already exists. Please use a different email.\n\nWhat would you like to do next?"
                        else:
                            response_text = f"**Error:** Could not create employee. Duplicate data detected.\n\nWhat would you like to do next?"
                        action_performed = "CREATE_EMPLOYEE_FAILED"

            elif action == "UPDATE_EMPLOYEE":
                employee_id = data.get("employee_id", "").upper()
                update_data = {k: v for k, v in data.items() if k != "employee_id"}

                employee = update_employee(employee_id, update_data)

                if employee:
                    result_data = {"employee": employee}
                    formatted = format_employee_details(employee)

                    if update_data.get("status") == "inactive":
                        response_text = f"**Employee marked as inactive.**\n{formatted}\n\nWhat would you like to do next?"
                    else:
                        response_text = f"**Employee updated successfully!**\n{formatted}\n\nWhat would you like to do next?"
                else:
                    response_text = f"Employee with ID '{employee_id}' not found.\n\nWhat would you like to do next?"

                action_performed = "UPDATE_EMPLOYEE"

            elif action == "ANALYZE_EMPLOYEES":
                log_debug("ANALYZE_EMPLOYEES: Fetching all employees for analysis")
                log_info(f"ANALYZE: Processing query - '{user_message}'")

                # Step 1: Fetch all employees
                employees = list_employees("all")
                result_data = {"employees": employees, "count": len(employees)}

                # Step 2: Call LLM again with data to analyze
                log_debug("ANALYZE_EMPLOYEES: Calling LLM to analyze data")
                response_text = call_gemini_analyze(user_message, employees)

                action_performed = "ANALYZE_EMPLOYEES"

        except Exception as e:
            log_debug(f"Error performing action: {str(e)}")
            response_text = f"Error performing action: {str(e)}\n\nWhat would you like to do next?"

    log_debug(f"Action performed: {action_performed}")
    log_debug(f"Response length: {len(response_text)} chars")
    log_debug("=" * 50)

    return ChatResponse(
        response=response_text,
        data=result_data,
        action_performed=action_performed
    )