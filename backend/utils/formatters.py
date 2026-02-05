"""Formatting utilities for employee data."""
def format_employee_table(employees: list) -> str:
    """Format employees as a simple table."""
    if not employees:
        return "No employees found."

    lines = []
    lines.append("| ID | Name | Department | Position | Status |")
    lines.append("|------|------|------------|----------|--------|")

    for emp in employees:
        lines.append(f"| {emp['employee_id']} | {emp['name']} | {emp['department']} | {emp['position']} | {emp['status']} |")

    return "\n".join(lines)


def format_employee_details(employee: dict) -> str:
    """Format a single employee's details."""
    return f"""
- **Employee ID:** {employee['employee_id']}
- **Name:** {employee['name']}
- **Email:** {employee['email']}
- **Phone:** {employee['phone']}
- **Department:** {employee['department']}
- **Position:** {employee['position']}
- **Salary:** ${employee['salary']:,.2f}
- **Join Date:** {employee['join_date']}
- **Status:** {employee['status']}
"""

