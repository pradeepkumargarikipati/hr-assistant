"""
CRUD operations for employees (PostgreSQL).
"""
from datetime import datetime
from typing import Optional
from psycopg2.errors import UniqueViolation

from backend.database.connection import get_db
from backend.utils.logging import log_debug, log_info


def row_to_dict(cursor, row):
    columns = [desc[0] for desc in cursor.description]
    return dict(zip(columns, row))


def get_next_employee_id() -> str:
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT employee_id FROM employees ORDER BY id DESC LIMIT 1"
        )
        row = cursor.fetchone()
        if row:
            last_id = int(row[0].replace("EMP", ""))
            return f"EMP{str(last_id + 1).zfill(3)}"
        return "EMP001"


def list_employees(filter_status: str = "all") -> list:
    log_debug(f"list_employees(filter_status={filter_status})")

    with get_db() as conn:
        cursor = conn.cursor()

        if filter_status == "active":
            query = "SELECT * FROM employees WHERE status='active' ORDER BY employee_id"
        elif filter_status == "inactive":
            query = "SELECT * FROM employees WHERE status='inactive' ORDER BY employee_id"
        else:
            query = "SELECT * FROM employees ORDER BY status DESC, employee_id"

        cursor.execute(query)
        rows = cursor.fetchall()
        return [row_to_dict(cursor, row) for row in rows]


def view_employee(employee_id: str) -> Optional[dict]:
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM employees WHERE employee_id=%s",
            (employee_id.upper(),)
        )
        row = cursor.fetchone()
        return row_to_dict(cursor, row) if row else None


def create_employee(data: dict) -> dict:
    employee_id = get_next_employee_id()
    now = datetime.now()

    with get_db() as conn:
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO employees (
                    employee_id, name, email, phone,
                    department, position, salary,
                    join_date, status, created_at, updated_at
                )
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'active',%s,%s)
            """, (
                employee_id,
                data["name"],
                data["email"],
                data.get("phone"),
                data.get("department"),
                data.get("position"),
                data.get("salary"),
                data.get("join_date"),
                now, now
            ))
        except UniqueViolation:
            raise ValueError("Employee with same email already exists")

    log_info(f"CREATE: Employee {employee_id}")
    return view_employee(employee_id)


def update_employee(employee_id: str, data: dict) -> Optional[dict]:
    existing = view_employee(employee_id)
    if not existing:
        return None

    fields = []
    values = []

    for field in [
        "name", "email", "phone",
        "department", "position",
        "salary", "join_date", "status"
    ]:
        if field in data and data[field] is not None:
            fields.append(f"{field}=%s")
            values.append(data[field])

    if not fields:
        return existing

    fields.append("updated_at=%s")
    values.append(datetime.now())
    values.append(employee_id.upper())

    query = f"""
        UPDATE employees
        SET {', '.join(fields)}
        WHERE employee_id=%s
    """

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(query, values)

    log_info(f"UPDATE: Employee {employee_id}")
    return view_employee(employee_id)


def seed_sample_data():
    sample_employees = [
        ("EMP001", "John Doe", "john.doe@company.com", "9876543210", "Engineering", "Software Engineer", 75000, "2023-01-15", "active"),
        ("EMP002", "Jane Smith", "jane.smith@company.com", "9876543211", "HR", "HR Manager", 85000, "2022-06-01", "active"),
        ("EMP003", "Bob Wilson", "bob.wilson@company.com", "9876543212", "Sales", "Sales Rep", 55000, "2023-03-20", "inactive"),
    ]

    with get_db() as conn:
        cursor = conn.cursor()
        for emp in sample_employees:
            try:
                cursor.execute("""
                    INSERT INTO employees (
                        employee_id, name, email, phone,
                        department, position, salary,
                        join_date, status
                    )
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """, emp)
            except UniqueViolation:
                conn.rollback()
