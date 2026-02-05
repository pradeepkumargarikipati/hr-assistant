"""File upload and download API routes."""
import uuid
from datetime import datetime
from fastapi import HTTPException, UploadFile, File
from fastapi.responses import StreamingResponse
from io import BytesIO

from backend.api.models import FileUploadResponse, BulkConfirmRequest
from backend.services.file_processor import extract_file_content, create_bulk_employees
from backend.services.gemini_service import analyze_file_with_llm
from backend.database.crud import list_employees
from backend.utils.logging import log_debug, log_info

# Storage for pending bulk operations (in production, use Redis or database)
pending_bulk_operations: dict = {}


def _format_resume_display(resume_data: dict) -> str:
    """Format resume data for display."""
    if not resume_data:
        return "Unable to extract structured resume data."
    
    lines = []
    
    # Basic info
    if resume_data.get("name"):
        lines.append(f"**Name:** {resume_data['name']}")
    if resume_data.get("email"):
        lines.append(f"**Email:** {resume_data['email']}")
    if resume_data.get("phone"):
        lines.append(f"**Phone:** {resume_data['phone']}")
    
    if lines:
        lines.append("")  # Empty line
    
    # Professional summary
    if resume_data.get("summary"):
        lines.append(f"**Professional Summary:**")
        lines.append(resume_data["summary"])
        lines.append("")
    
    # Education
    if resume_data.get("education"):
        lines.append("**Education:**")
        education = resume_data["education"]
        if isinstance(education, list):
            for edu in education:
                if isinstance(edu, dict):
                    edu_line = f"- {edu.get('degree', 'Degree')} from {edu.get('institution', 'Institution')}"
                    if edu.get('year'):
                        edu_line += f" ({edu.get('year')})"
                    lines.append(edu_line)
                else:
                    lines.append(f"- {edu}")
        else:
            lines.append(f"- {education}")
        lines.append("")
    
    # Experience
    if resume_data.get("experience"):
        lines.append("**Work Experience:**")
        experience = resume_data["experience"]
        if isinstance(experience, list):
            for exp in experience:
                if isinstance(exp, dict):
                    exp_line = f"- {exp.get('position', 'Position')} at {exp.get('company', 'Company')}"
                    if exp.get('duration'):
                        exp_line += f" ({exp.get('duration')})"
                    lines.append(exp_line)
                    if exp.get('description'):
                        lines.append(f"  {exp.get('description')}")
                else:
                    lines.append(f"- {exp}")
        else:
            lines.append(f"- {experience}")
        lines.append("")
    
    # Skills
    if resume_data.get("skills"):
        lines.append("**Skills:**")
        skills = resume_data["skills"]
        if isinstance(skills, list):
            lines.append(", ".join(str(s) for s in skills))
        else:
            lines.append(str(skills))
        lines.append("")
    
    return "\n".join(lines) if lines else "Resume data extracted but contains no structured information."


async def handle_file_upload(file: UploadFile) -> FileUploadResponse:
    """
    Handle file upload, extract content, and analyze if it's employee-related data.
    Supports: CSV, Excel, PDF, Word, Images, Text files, JSON
    """
    log_debug("=" * 50)
    log_debug(f"/upload-file endpoint called")
    log_debug(f"Filename: {file.filename}, Content-Type: {file.content_type}")

    try:
        # Read file content
        file_bytes = await file.read()
        log_debug(f"File size: {len(file_bytes)} bytes")

        # Extract content based on file type
        extraction_result = extract_file_content(
            file_bytes,
            file.filename,
            file.content_type or ""
        )

        if not extraction_result["success"]:
            return FileUploadResponse(
                success=False,
                is_employee_data=False,
                message=f"Failed to process file: {extraction_result.get('error', 'Unknown error')}",
                error=extraction_result.get("error")
            )

        # Analyze the content with LLM
        image_bytes = extraction_result.get("image_bytes") if extraction_result["file_type"] == "image" else None
        analysis = analyze_file_with_llm(
            extraction_result["content"],
            file.filename,
            extraction_result["file_type"],
            image_bytes
        )

        if "error" in analysis and analysis.get("error"):
            return FileUploadResponse(
                success=False,
                is_employee_data=False,
                message=f"Error analyzing file: {analysis['error']}",
                error=analysis["error"]
            )

        # Check if it's employee data
        if not analysis.get("is_employee_data", False):
            # Check if it's a resume
            if analysis.get("is_resume", False):
                log_info(f"FILE UPLOAD: Resume/CV detected - {file.filename}")
                resume_data = analysis.get("resume_data", {})
                
                # Format resume data for display
                resume_summary = _format_resume_display(resume_data)
                
                return FileUploadResponse(
                    success=True,
                    is_employee_data=False,
                    is_resume=True,
                    message="📄 **Resume/CV Detected**\n\n" + resume_summary + "\n\n💡 **Note:** This appears to be a resume/CV document. This system manages existing employee records, not candidate applications.\n\nIf you'd like to add this person as an employee, please use the chat to create a new employee record with the required details.",
                    summary=analysis.get("summary", "Resume/CV document detected."),
                    resume_data=resume_data
                )
            else:
                # Not employee data and not a resume - provide specific feedback
                log_info(f"FILE UPLOAD: Non-employee data detected - {file.filename}")
                
                # Analyze summary to provide more specific message
                summary = analysis.get("summary", "").lower()
                data_type_msg = ""
                
                # Detect specific data types from summary
                if any(keyword in summary for keyword in ["customer", "client", "user account", "member"]):
                    data_type_msg = "📊 **Customer/Client Data Detected**\n\n"
                    data_type_msg += "This appears to be customer or client information, not employee data.\n\n"
                elif any(keyword in summary for keyword in ["vendor", "supplier", "partner"]):
                    data_type_msg = "📊 **Vendor/Partner Data Detected**\n\n"
                    data_type_msg += "This appears to be vendor, supplier, or partner information, not employee data.\n\n"
                elif any(keyword in summary for keyword in ["product", "inventory", "catalog"]):
                    data_type_msg = "📊 **Product/Inventory Data Detected**\n\n"
                    data_type_msg += "This appears to be product or inventory information, not employee data.\n\n"
                elif any(keyword in summary for keyword in ["financial", "sales", "revenue", "transaction"]):
                    data_type_msg = "📊 **Financial/Sales Data Detected**\n\n"
                    data_type_msg += "This appears to be financial or sales information, not employee data.\n\n"
                elif any(keyword in summary for keyword in ["student", "patient", "member"]):
                    data_type_msg = "📊 **Non-Employee Profile Detected**\n\n"
                    data_type_msg += "This appears to be student, patient, or member information, not employee data.\n\n"
                else:
                    data_type_msg = "📊 **Non-HR Data Detected**\n\n"
                    data_type_msg += "The uploaded file does not contain employee or HR-related information.\n\n"
                
                # Add helpful information
                data_type_msg += "🤖 **What I Can Help With:**\n"
                data_type_msg += "I am an HR Assistant specialized in managing employee data. I can help you with:\n"
                data_type_msg += "- Managing employee records (add, update, view employees)\n"
                data_type_msg += "- Processing employee lists from CSV/Excel files\n"
                data_type_msg += "- Analyzing employee data (salary comparisons, department statistics)\n"
                data_type_msg += "- Reviewing resumes/CVs for potential candidates\n\n"
                data_type_msg += "💡 **What I Cannot Handle:**\n"
                data_type_msg += "- Customer or client management data\n"
                data_type_msg += "- Vendor or supplier information\n"
                data_type_msg += "- Product catalogs or inventory\n"
                data_type_msg += "- Financial reports (except payroll)\n"
                data_type_msg += "- Sales or marketing data\n\n"
                
                # Include the summary if available
                if analysis.get("summary"):
                    data_type_msg += f"**File Analysis:** {analysis.get('summary')}\n\n"
                
                data_type_msg += "Please upload employee-related data or ask me about HR management tasks!"
                
                return FileUploadResponse(
                    success=True,
                    is_employee_data=False,
                    is_resume=False,
                    message=data_type_msg,
                    summary=analysis.get("summary", "The uploaded file does not contain employee-related data.")
                )

        # It's employee data - determine the action
        data_type = analysis.get("data_type", "")
        employee_count = analysis.get("employee_count", 0)
        extracted_employees = analysis.get("extracted_employees", [])

        log_info(f"FILE UPLOAD: Employee data detected - {file.filename}, Type: {data_type}, Count: {employee_count}")

        # Handle bulk employee creation
        if data_type == "BULK_EMPLOYEES" and employee_count > 0:
            # Generate operation ID and store pending operation
            operation_id = str(uuid.uuid4())
            pending_bulk_operations[operation_id] = {
                "employees": extracted_employees,
                "filename": file.filename,
                "created_at": datetime.now().isoformat(),
                "status": "pending_confirmation"
            }

            # Create preview (show first 5 employees)
            preview_data = extracted_employees[:5]

            return FileUploadResponse(
                success=True,
                is_employee_data=True,
                requires_confirmation=True,
                operation_id=operation_id,
                message=f"Found {employee_count} employee records ready for bulk creation.",
                summary=analysis.get("summary", ""),
                employee_count=employee_count,
                preview_data=preview_data,
                execution_plan=analysis.get("execution_plan", f"Create {employee_count} employees in the database.")
            )

        # Handle single employee creation
        elif data_type == "SINGLE_EMPLOYEE" and extracted_employees:
            # For single employee, also ask for confirmation
            operation_id = str(uuid.uuid4())
            pending_bulk_operations[operation_id] = {
                "employees": extracted_employees,
                "filename": file.filename,
                "created_at": datetime.now().isoformat(),
                "status": "pending_confirmation"
            }

            # Create user-friendly message
            emp = extracted_employees[0]
            employee_summary = f"""
**Employee Details Found:**
- Name: {emp.get('name', 'N/A')}
- Email: {emp.get('email', 'N/A')}
- Phone: {emp.get('phone', 'N/A')}
- Position: {emp.get('position', 'N/A')}
- Department: {emp.get('department', 'N/A')}
- Salary: {emp.get('salary', 'N/A')}
- Join Date: {emp.get('join_date', 'Will use today\'s date')}
"""

            return FileUploadResponse(
                success=True,
                is_employee_data=True,
                is_resume=False,
                requires_confirmation=True,
                operation_id=operation_id,
                message=f"👤 **Employee Profile Detected!**\n\n{employee_summary}\n Would you like to add this employee to the database?",
                summary=analysis.get("summary", ""),
                employee_count=1,
                preview_data=extracted_employees,
                execution_plan=analysis.get("execution_plan", "Create 1 employee in the database.")
            )

        # Employee data detected but couldn't extract specific records
        else:
            return FileUploadResponse(
                success=True,
                is_employee_data=True,
                is_resume=False,
                requires_confirmation=False,
                message="⚠️ **Employee-related content detected**, but I couldn't extract structured employee records for import.\n\n" +
                       "**Possible reasons:**\n" +
                       "- The file may be a narrative document (like a report) rather than structured data\n" +
                       "- Missing required fields (name and email are mandatory)\n" +
                       "- Data format is not in a table/list structure\n\n" +
                       "**What you can do:**\n" +
                       "- Upload a CSV or Excel file with columns: Name, Email, Phone, Department, Position, Salary, Join_Date\n" +
                       "- Or use the chat to add employees one by one",
                summary=analysis.get("summary", ""),
                execution_plan="Please ensure the file contains structured employee data with at least name and email fields in a tabular format."
            )

    except Exception as e:
        log_debug(f"File upload error: {str(e)}")
        return FileUploadResponse(
            success=False,
            is_employee_data=False,
            message=f"Error processing file: {str(e)}",
            error=str(e)
        )


async def handle_bulk_confirm(request: BulkConfirmRequest) -> dict:
    """
    Handle user confirmation for bulk employee creation.
    """
    log_debug("=" * 50)
    log_debug(f"/confirm-bulk-create endpoint called")
    log_debug(f"Operation ID: {request.operation_id}, Confirmed: {request.confirmed}")

    operation_id = request.operation_id

    # Check if operation exists
    if operation_id not in pending_bulk_operations:
        raise HTTPException(
            status_code=404,
            detail="Operation not found or has expired. Please upload the file again."
        )

    operation = pending_bulk_operations[operation_id]

    if request.confirmed:
        # User confirmed - proceed with bulk creation
        employees = operation["employees"]
        result = create_bulk_employees(employees)

        # Clean up the pending operation
        del pending_bulk_operations[operation_id]

        # Format response
        if result["total_created"] > 0:
            created_list = "\n".join([
                f"- {emp['name']} ({emp['employee_id']}) - {emp['email']}"
                for emp in result["created"]
            ])

            response_msg = f"**Successfully created {result['total_created']} employee(s):**\n{created_list}"

            if result["total_failed"] > 0:
                failed_list = "\n".join([
                    f"- {f['data'].get('name', 'Unknown')}: {f['error']}"
                    for f in result["failed"]
                ])
                response_msg += f"\n\n**Failed to create {result['total_failed']} employee(s):**\n{failed_list}"

            response_msg += "\n\nWhat would you like to do next?"

            return {
                "success": True,
                "message": response_msg,
                "created_count": result["total_created"],
                "failed_count": result["total_failed"],
                "created_employees": result["created"],
                "failed_employees": result["failed"]
            }
        else:
            return {
                "success": False,
                "message": f"Failed to create employees. Errors:\n" + "\n".join([
                    f"- {f['data'].get('name', 'Unknown')}: {f['error']}"
                    for f in result["failed"]
                ]),
                "created_count": 0,
                "failed_count": result["total_failed"]
            }

    else:
        # User declined - clean up and ask what to do
        del pending_bulk_operations[operation_id]

        user_msg = request.user_message or ""

        return {
            "success": True,
            "message": "Bulk creation cancelled. The uploaded data has been discarded.\n\nWhat would you like to do instead?",
            "cancelled": True,
            "user_feedback": user_msg
        }


async def handle_download_employees():
    """Download all employees as an Excel file."""
    log_debug("=" * 50)
    log_debug("/download-employees endpoint called")

    try:
        import openpyxl
        from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

        # Fetch all employees
        employees = list_employees("all")

        if not employees:
            raise HTTPException(status_code=404, detail="No employees found to export")

        # Create workbook
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Employees"

        # Define headers
        headers = ["Employee ID", "Name", "Email", "Phone", "Department", "Position", "Salary", "Join Date", "Status"]

        # Style definitions
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_alignment = Alignment(horizontal="center", vertical="center")
        thin_border = Border(
            left=Side(style="thin"),
            right=Side(style="thin"),
            top=Side(style="thin"),
            bottom=Side(style="thin")
        )

        # Write headers
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            cell.border = thin_border

        # Write employee data
        for row_num, emp in enumerate(employees, 2):
            ws.cell(row=row_num, column=1, value=emp["employee_id"]).border = thin_border
            ws.cell(row=row_num, column=2, value=emp["name"]).border = thin_border
            ws.cell(row=row_num, column=3, value=emp["email"]).border = thin_border
            ws.cell(row=row_num, column=4, value=emp["phone"]).border = thin_border
            ws.cell(row=row_num, column=5, value=emp["department"]).border = thin_border
            ws.cell(row=row_num, column=6, value=emp["position"]).border = thin_border
            ws.cell(row=row_num, column=7, value=emp["salary"]).border = thin_border
            ws.cell(row=row_num, column=8, value=emp["join_date"]).border = thin_border
            ws.cell(row=row_num, column=9, value=emp["status"]).border = thin_border

        # Auto-adjust column widths
        column_widths = [12, 20, 30, 15, 15, 20, 12, 12, 10]
        for col, width in enumerate(column_widths, 1):
            ws.column_dimensions[openpyxl.utils.get_column_letter(col)].width = width

        # Save to BytesIO
        output = BytesIO()
        wb.save(output)
        output.seek(0)

        # Generate filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"employees_{timestamp}.xlsx"

        log_info(f"DOWNLOAD: Exported {len(employees)} employees to Excel")

        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )

    except ImportError:
        raise HTTPException(
            status_code=500,
            detail="openpyxl library not installed. Install with: pip install openpyxl"
        )
    except Exception as e:
        log_debug(f"Download error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error generating Excel file: {str(e)}")


async def get_pending_operations():
    """Get list of pending bulk operations (for debugging/admin)."""
    return {
        "count": len(pending_bulk_operations),
        "operations": [
            {
                "id": op_id,
                "filename": op["filename"],
                "employee_count": len(op["employees"]),
                "created_at": op["created_at"],
                "status": op["status"]
            }
            for op_id, op in pending_bulk_operations.items()
        ]
    }