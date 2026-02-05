"""Formatting utilities for frontend display."""
def format_preview_table(preview_data: list) -> str:
    """Format employee preview data as a markdown table."""
    if not preview_data:
        return ""
    all_keys = set()
    for item in preview_data:
        all_keys.update(item.keys())
    priority_fields = ["name", "email", "department", "position", "salary", "phone"]
    ordered_keys = [k for k in priority_fields if k in all_keys]
    ordered_keys.extend([k for k in all_keys if k not in priority_fields])
    display_keys = ordered_keys[:6]
    header = "| " + " | ".join(k.title() for k in display_keys) + " |"
    separator = "|" + "|".join(["---"] * len(display_keys)) + "|"
    rows = ["| " + " | ".join(str(item.get(k, "")) for k in display_keys) + " |" for item in preview_data]
    return "\n".join([header, separator] + rows)

