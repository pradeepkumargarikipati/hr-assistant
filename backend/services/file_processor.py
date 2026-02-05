"""File processing service for extracting content from various file types."""
import os
import re
import json
import csv
import psycopg2
from datetime import datetime
from typing import Dict, Any, List, Optional
from io import BytesIO

from backend.utils.logging import log_debug, log_info
from backend.database.crud import create_employee

# Regex patterns for fallback extraction (when LLM does not detect employee data)
_RE_EMAIL = re.compile(
    r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
    re.IGNORECASE
)
_RE_PHONE = re.compile(
    r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{2,4}\)?[-.\s]?\d{2,4}[-.\s]?\d{2,4}(?:[-.\s]?\d{2,4})?|\d{10,}"
)
_RE_SALARY = re.compile(
    r"(?:salary|sal|compensation)\s*[:\-]\s*[\$]?([\d,]+(?:\.[\d]{2})?)|[\$₹Rs]\.?\s*([\d,]+(?:\.[\d]{2})?)|(\d{4,})\s*(?:USD|per\s*year|/yr|salary)?",
    re.IGNORECASE
)
_RE_DATE = re.compile(
    r"(?:join(?:\s*date)?|date|doj|joining)\s*[:\-]\s*([^\n,]+)|(\d{4}-\d{2}-\d{2})|(\d{1,2}/\d{1,2}/\d{2,4})",
    re.IGNORECASE
)
_RE_LABELED = re.compile(
    r"(?:^|\n)\s*(name|email|phone|mobile|department|dept|position|title|designation|salary|join\s*date|date|status)\s*[:\-]\s*([^\n]+)",
    re.IGNORECASE
)
_RE_STATUS = re.compile(
    r"status\s*[:\-]\s*(active|inactive|employed|left)",
    re.IGNORECASE
)


def extract_file_content(file_bytes: bytes, filename: str, content_type: str) -> Dict[str, Any]:
    """
    Extract content from uploaded file based on its type.
    Returns dict with 'success', 'content', 'file_type', and 'error' keys.
    """
    log_debug(f"extract_file_content() called for file: {filename}, content_type: {content_type}")

    result = {
        "success": False,
        "content": "",
        "file_type": "",
        "error": None,
        "filename": filename
    }

    # Determine file type from extension and content type
    ext = os.path.splitext(filename)[1].lower()

    try:
        # CSV files
        if ext == '.csv' or content_type == 'text/csv':
            result["file_type"] = "csv"
            content = file_bytes.decode('utf-8', errors='ignore')
            reader = csv.reader(content.splitlines())
            rows = list(reader)
            if rows:
                result["content"] = json.dumps(rows, indent=2)
                result["success"] = True
                log_debug(f"CSV extracted: {len(rows)} rows")

        # Excel files
        elif ext in ['.xlsx', '.xls'] or content_type in ['application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'application/vnd.ms-excel']:
            result["file_type"] = "excel"
            try:
                import openpyxl
                wb = openpyxl.load_workbook(BytesIO(file_bytes), data_only=True)
                all_data = []
                for sheet_name in wb.sheetnames:
                    sheet = wb[sheet_name]
                    sheet_data = []
                    for row in sheet.iter_rows(values_only=True):
                        sheet_data.append([str(cell) if cell is not None else "" for cell in row])
                    if sheet_data:
                        all_data.append({"sheet": sheet_name, "data": sheet_data})
                result["content"] = json.dumps(all_data, indent=2)
                result["success"] = True
                log_debug(f"Excel extracted: {len(all_data)} sheets")
            except ImportError:
                result["error"] = "openpyxl library not installed. Install with: pip install openpyxl"

        # PDF files
        elif ext == '.pdf' or content_type == 'application/pdf':
            result["file_type"] = "pdf"
            try:
                import PyPDF2
                pdf_reader = PyPDF2.PdfReader(BytesIO(file_bytes))
                text_content = []
                for page_num, page in enumerate(pdf_reader.pages):
                    text = page.extract_text()
                    if text:
                        text_content.append(f"Page {page_num + 1}:\n{text}")
                result["content"] = "\n\n".join(text_content)
                result["success"] = True
                log_debug(f"PDF extracted: {len(pdf_reader.pages)} pages")
            except ImportError:
                result["error"] = "PyPDF2 library not installed. Install with: pip install PyPDF2"

        # Word documents
        elif ext in ['.docx', '.doc'] or content_type in ['application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'application/msword']:
            result["file_type"] = "word"
            try:
                import docx
                doc = docx.Document(BytesIO(file_bytes))
                paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]

                # Also extract tables
                tables_content = []
                for table in doc.tables:
                    table_data = []
                    for row in table.rows:
                        row_data = [cell.text for cell in row.cells]
                        table_data.append(row_data)
                    tables_content.append(table_data)

                content_parts = []
                if paragraphs:
                    content_parts.append("Text:\n" + "\n".join(paragraphs))
                if tables_content:
                    content_parts.append("Tables:\n" + json.dumps(tables_content, indent=2))

                result["content"] = "\n\n".join(content_parts)
                result["success"] = True
                log_debug(f"Word extracted: {len(paragraphs)} paragraphs, {len(tables_content)} tables")
            except ImportError:
                result["error"] = "python-docx library not installed. Install with: pip install python-docx"

        # Image files (for OCR or description)
        elif ext in ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp'] or content_type.startswith('image/'):
            result["file_type"] = "image"
            # For images, we'll send them to Gemini Vision
            result["content"] = "[IMAGE FILE - Will be processed by vision model]"
            result["image_bytes"] = file_bytes
            result["success"] = True
            log_debug(f"Image file detected: {filename}")

        # Plain text files
        elif ext in ['.txt', '.text', '.log', '.md', '.json'] or content_type.startswith('text/'):
            result["file_type"] = "text"
            result["content"] = file_bytes.decode('utf-8', errors='ignore')
            result["success"] = True
            log_debug(f"Text file extracted: {len(result['content'])} characters")

        # JSON files
        elif ext == '.json' or content_type == 'application/json':
            result["file_type"] = "json"
            content = file_bytes.decode('utf-8', errors='ignore')
            # Validate and pretty-print JSON
            try:
                parsed = json.loads(content)
                result["content"] = json.dumps(parsed, indent=2)
            except json.JSONDecodeError:
                result["content"] = content
            result["success"] = True
            log_debug(f"JSON file extracted")

        # Unknown file type - try to read as text
        else:
            result["file_type"] = "unknown"
            try:
                result["content"] = file_bytes.decode('utf-8', errors='ignore')
                result["success"] = True
                log_debug(f"Unknown file type, attempted text extraction")
            except Exception:
                result["error"] = f"Cannot process file type: {ext or content_type}"

    except Exception as e:
        result["error"] = f"Error processing file: {str(e)}"
        log_debug(f"File extraction error: {str(e)}")

    return result


def _normalize_date(value: str) -> Optional[str]:
    """Try to normalize a date string to YYYY-MM-DD."""
    if not value or not value.strip():
        return None
    value = value.strip()
    # Already YYYY-MM-DD
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", value)
    if m:
        return value[:10]
    # DD/MM/YYYY or DD-MM-YYYY
    m = re.match(r"(\d{1,2})[/\-](\d{1,2})[/\-](\d{2,4})", value)
    if m:
        d, mo, y = m.group(1), m.group(2), m.group(3)
        if len(y) == 2:
            y = "20" + y
        return f"{y}-{mo.zfill(2)}-{d.zfill(2)}"
    # Month name patterns (simple)
    months = {"jan": "01", "feb": "02", "mar": "03", "apr": "04", "may": "05", "jun": "06",
              "jul": "07", "aug": "08", "sep": "09", "oct": "10", "nov": "11", "dec": "12"}
    for name, num in months.items():
        if name in value.lower():
            y = re.search(r"20\d{2}|\d{4}", value)
            if y:
                return f"{y.group(0)}-{num}-01"
    return value


def _normalize_salary(value: str) -> Optional[float]:
    """Extract numeric salary from string."""
    if not value:
        return None
    cleaned = re.sub(r"[^\d.]", "", value)
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _normalize_status(value: str) -> str:
    """Normalize status to active/inactive."""
    if not value:
        return "active"
    v = value.strip().lower()
    if v in ("inactive", "left", "resigned", "terminated"):
        return "inactive"
    return "active"


def extract_employee_fields_from_text(content: str) -> List[Dict[str, Any]]:
    """
    Fallback extraction of employee-like fields from raw document text when the LLM
    fails to detect structured employee data. Uses regex and key-value patterns to
    extract: name, email, phone, salary, status, position, department, join_date.

    Returns a list of dicts; each dict has at least one of name or email (records
    without both are skipped). Use when is_employee_data is False but the document
    may still contain employee information (e.g. Word docs with mixed content).
    """
    if not content or not content.strip():
        return []

    results: List[Dict[str, Any]] = []
    seen_emails: set = set()

    # Split into blocks: paragraphs (double newline) or table-like chunks
    blocks = re.split(r"\n\s*\n", content)
    blocks = [b.strip() for b in blocks if b.strip()]

    for block in blocks:
        record: Dict[str, Any] = {
            "name": None,
            "email": None,
            "phone": None,
            "salary": None,
            "status": "active",
            "position": None,
            "department": None,
            "join_date": None,
        }

        # Labeled fields (Name: X, Email: Y, etc.)
        for m in _RE_LABELED.finditer(block):
            label, val = m.group(1).strip().lower(), m.group(2).strip()
            if not val:
                continue
            if label in ("name",):
                record["name"] = val
            elif label in ("email",):
                record["email"] = val
                seen_emails.add(val.lower())
            elif label in ("phone", "mobile"):
                record["phone"] = val
            elif label in ("department", "dept"):
                record["department"] = val
            elif label in ("position", "title", "designation"):
                record["position"] = val
            elif label in ("salary",):
                record["salary"] = _normalize_salary(val)
            elif label in ("join date", "date"):
                record["join_date"] = _normalize_date(val)
            elif label in ("status",):
                record["status"] = _normalize_status(val)

        # Status line
        sm = _RE_STATUS.search(block)
        if sm:
            record["status"] = _normalize_status(sm.group(1))

        # Unlabeled email in block (if we don't have one yet)
        if not record["email"]:
            for em in _RE_EMAIL.finditer(block):
                candidate = em.group(0)
                if candidate.lower() not in seen_emails:
                    record["email"] = candidate
                    seen_emails.add(candidate.lower())
                    break

        # Unlabeled phone
        if not record["phone"]:
            for ph in _RE_PHONE.finditer(block):
                candidate = ph.group(0).strip()
                if len(candidate) >= 10 and not re.match(r"^\d{4}-\d{2}-\d{2}$", candidate):
                    record["phone"] = candidate
                    break

        # Unlabeled salary (first number that looks like salary in block)
        if record["salary"] is None:
            for sm in _RE_SALARY.finditer(block):
                for g in sm.groups():
                    if g:
                        s = _normalize_salary(g)
                        if s and 1000 <= s <= 1e7:
                            record["salary"] = s
                            break
                if record["salary"] is not None:
                    break

        # Unlabeled date (join date style)
        if not record["join_date"]:
            for dm in _RE_DATE.finditer(block):
                for g in dm.groups():
                    if g and g.strip():
                        d = _normalize_date(g.strip())
                        if d:
                            record["join_date"] = d
                            break
                if record["join_date"]:
                    break

        # Keep only if we have email (required for DB); add placeholder name if missing
        if record["email"]:
            if not record["name"]:
                record["name"] = "Unknown"
            record["status"] = record["status"] or "active"
            results.append(record)

    # If no block-based records, try "one record per email" from full content
    if not results:
        for em in _RE_EMAIL.finditer(content):
            email = em.group(0)
            if email.lower() in seen_emails:
                continue
            seen_emails.add(email.lower())
            # Context: 200 chars before and after email
            start = max(0, em.start() - 200)
            end = min(len(content), em.end() + 200)
            context = content[start:end]
            rec = {
                "name": None,
                "email": email,
                "phone": None,
                "salary": None,
                "status": "active",
                "position": None,
                "department": None,
                "join_date": None,
            }
            for m in _RE_LABELED.finditer(context):
                label, val = m.group(1).strip().lower(), m.group(2).strip()
                if label in ("name",) and not rec["name"]:
                    rec["name"] = val
                elif label in ("phone", "mobile") and not rec["phone"]:
                    rec["phone"] = val
                elif label in ("department", "dept") and not rec["department"]:
                    rec["department"] = val
                elif label in ("position", "title", "designation") and not rec["position"]:
                    rec["position"] = val
                elif label in ("salary",) and rec["salary"] is None:
                    rec["salary"] = _normalize_salary(val)
                elif label in ("join date", "date") and not rec["join_date"]:
                    rec["join_date"] = _normalize_date(val)
                elif label in ("status",):
                    rec["status"] = _normalize_status(val)
            if not rec["phone"]:
                for ph in _RE_PHONE.finditer(context):
                    c = ph.group(0).strip()
                    if len(c) >= 10:
                        rec["phone"] = c
                        break
            if not rec["name"]:
                rec["name"] = "Unknown"
            results.append(rec)

    log_debug(f"extract_employee_fields_from_text() found {len(results)} record(s)")
    return results


def create_bulk_employees(employees: List[Dict]) -> Dict[str, Any]:
    """Create multiple employees in the database."""
    log_debug(f"create_bulk_employees() called with {len(employees)} employees")

    created = []
    failed = []

    for emp_data in employees:
        try:
            # Ensure required fields
            if not emp_data.get("name") or not emp_data.get("email"):
                failed.append({
                    "data": emp_data,
                    "error": "Missing required fields (name or email)"
                })
                continue

            # Set default join_date if not provided
            if not emp_data.get("join_date"):
                emp_data["join_date"] = datetime.now().strftime("%Y-%m-%d")

            employee = create_employee(emp_data)
            created.append(employee)

        except psycopg2.IntegrityError as e:
            failed.append({
                "data": emp_data,
                "error": f"Duplicate entry: {str(e)}"
            })
        except Exception as e:
            failed.append({
                "data": emp_data,
                "error": str(e)
            })

    log_info(f"BULK CREATE: {len(created)} employees created, {len(failed)} failed")

    return {
        "created": created,
        "failed": failed,
        "total_created": len(created),
        "total_failed": len(failed)
    }

