"""Chat component for displaying messages and handling input."""
import streamlit as st
from frontend.services.api_client import api_client
from frontend.components.file_upload import add_message, process_file_upload


def render_chat_messages():
    """Display all chat messages."""
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])


def handle_chat_input(prompt: str):
    """Handle chat input from user."""
    attached = st.session_state.attached_file

    # If file is attached, process file with message
    if attached:
        with st.spinner(f"Processing {attached.name}..."):
            process_file_upload(attached, prompt if prompt.strip() else "")

        # Clear attached file
        st.session_state.attached_file = None
        st.session_state.file_key += 1

    else:
        # No file, just text message
        if prompt.strip():
            st.session_state.messages.append({"role": "user", "content": prompt})

            with st.spinner("Thinking..."):
                assistant_response = api_client.chat(prompt, st.session_state.conversation_history)

            st.session_state.conversation_history.append({"role": "user", "content": prompt})
            st.session_state.conversation_history.append({"role": "assistant", "content": assistant_response})

            if len(st.session_state.conversation_history) > 20:
                st.session_state.conversation_history = st.session_state.conversation_history[-20:]

            st.session_state.messages.append({"role": "assistant", "content": assistant_response})


def render_file_indicator():
    """Show indicator if file is attached."""
    if st.session_state.attached_file:
        st.info(f"File attached: **{st.session_state.attached_file.name}** - Type message + Enter, or click Send in sidebar")

