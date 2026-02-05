"""File upload component and handlers."""
import streamlit as st
from frontend.services.api_client import api_client
from frontend.utils.formatters import format_preview_table


def add_message(role: str, content: str):
    """Add a message to the chat history."""
    st.session_state.messages.append({"role": role, "content": content})
    if role in ["user", "assistant"]:
        st.session_state.conversation_history.append({"role": role, "content": content})
        if len(st.session_state.conversation_history) > 20:
            st.session_state.conversation_history = st.session_state.conversation_history[-20:]


def process_file_upload(file, user_message: str = ""):
    """Process uploaded file and return response."""
    add_message("user", f"[Uploaded: {file.name}]" + (f" - {user_message}" if user_message else ""))

    result = api_client.upload_file(file)

    if result.get("success"):
        if result.get("is_resume"):
            # Handle resume display
            add_message("assistant", result.get("message", "Resume detected."))
        elif result.get("is_employee_data"):
            if result.get("requires_confirmation"):
                st.session_state.pending_operation = {
                    "operation_id": result.get("operation_id"),
                    "employee_count": result.get("employee_count"),
                    "preview_data": result.get("preview_data"),
                    "summary": result.get("summary"),
                    "execution_plan": result.get("execution_plan")
                }
                msg = f"**{result.get('message')}**\n\n"
                if result.get("summary"):
                    msg += f"{result.get('summary')}\n\n"
                msg += "Please confirm to proceed."
                add_message("assistant", msg)
            else:
                add_message("assistant", result.get("message", "File processed."))
        else:
            add_message("assistant", result.get("message", "Not employee data."))
    else:
        add_message("assistant", f"Error: {result.get('message', 'Failed.')}")


def send_file_only():
    """Send attached file without message."""
    if st.session_state.attached_file:
        process_file_upload(st.session_state.attached_file, "")
        st.session_state.attached_file = None
        st.session_state.file_key += 1


def render_pending_confirmation():
    """Render the pending confirmation dialog."""
    if st.session_state.pending_operation:
        op = st.session_state.pending_operation
        st.markdown("---")
        st.markdown(f"**Employees to create:** {op.get('employee_count', 0)}")

        if op.get("preview_data"):
            st.markdown(format_preview_table(op["preview_data"]))
            if op.get("employee_count", 0) > 5:
                st.caption(f"...and {op['employee_count'] - 5} more")

        col1, col2 = st.columns(2)
        with col1:
            if st.button("Yes, Create All", type="primary"):
                with st.spinner("Creating..."):
                    result = api_client.confirm_bulk_create(op["operation_id"], True)
                add_message("assistant", result.get("message", "Done."))
                st.session_state.pending_operation = None
                st.rerun()
        with col2:
            if st.button("No, Cancel"):
                result = api_client.confirm_bulk_create(op["operation_id"], False)
                add_message("assistant", result.get("message", "Cancelled."))
                st.session_state.pending_operation = None
                st.rerun()
        st.markdown("---")