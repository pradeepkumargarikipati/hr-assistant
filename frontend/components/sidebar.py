"""Sidebar component for file upload and quick commands."""
import streamlit as st
from frontend.services.api_client import api_client


def render_sidebar():
    """Render the sidebar with file upload and download options."""
    with st.sidebar:
        st.markdown("### Attach File")
        uploaded_file = st.file_uploader(
            "Select employee data file",
            type=["csv", "xlsx", "xls", "pdf", "docx", "doc", "txt", "json", "png", "jpg", "jpeg"],
            key=f"uploader_{st.session_state.file_key}",
            label_visibility="collapsed"
        )

        # Store attached file in session state
        if uploaded_file:
            st.session_state.attached_file = uploaded_file

        if st.session_state.attached_file:
            st.success(f"Ready: {st.session_state.attached_file.name}")

            col1, col2 = st.columns(2)
            with col1:
                if st.button("Send", type="primary", use_container_width=True):
                    from frontend.components.file_upload import send_file_only
                    send_file_only()
                    st.rerun()
            with col2:
                if st.button("Remove", use_container_width=True):
                    st.session_state.attached_file = None
                    st.session_state.file_key += 1
                    st.rerun()

        st.markdown("---")
        st.markdown("### Download")

        @st.cache_data(ttl=10)
        def fetch_employee_excel():
            """Fetch employee Excel file from API."""
            return api_client.download_employees()

        excel_data = fetch_employee_excel()
        if excel_data["success"]:
            st.download_button(
                label="Download All Employees",
                data=excel_data["data"],
                file_name=excel_data["filename"],
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )
        else:
            st.button("Download All Employees", use_container_width=True, disabled=True)
            st.caption(excel_data.get("error", "Error loading data"))

        st.markdown("---")
        st.markdown("### Quick Commands")
        st.markdown("""
- Show all employees
- Add a new employee
- Update employee EMP001
- Delete employee EMP002
""")

        st.markdown("---")
        if st.button("Clear Chat", use_container_width=True):
            st.session_state.messages = []
            st.session_state.conversation_history = []
            st.session_state.pending_operation = None
            st.session_state.attached_file = None
            st.session_state.file_key += 1
            st.rerun()

