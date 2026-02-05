"""Main Streamlit application."""
import streamlit as st
from frontend.components.sidebar import render_sidebar
from frontend.components.chat import render_chat_messages, handle_chat_input, render_file_indicator
from frontend.components.file_upload import render_pending_confirmation

# Page config
st.set_page_config(
    page_title="HR Assistant Chatbot",
    page_icon="briefcase",
    layout="centered"
)

# Custom CSS
st.markdown("""
<style>
    [data-testid="stSidebarUserContent"] {
        padding-top: 1rem !important;
    }
    [data-testid="stSidebarHeader"] {
        display: none !important;
    }
    .main .block-container {
        padding-top: 1rem !important;
    }
</style>
""", unsafe_allow_html=True)

# Title
st.title("HR Assistant Chatbot")
st.markdown("*Manage employees through natural conversation or file uploads*")

# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []

if "conversation_history" not in st.session_state:
    st.session_state.conversation_history = []

if "pending_operation" not in st.session_state:
    st.session_state.pending_operation = None

if "file_key" not in st.session_state:
    st.session_state.file_key = 0

if "attached_file" not in st.session_state:
    st.session_state.attached_file = None

# Render sidebar
render_sidebar()

# Display chat messages
render_chat_messages()

# Pending confirmation dialog
render_pending_confirmation()

# Show indicator if file is attached (above chat input)
render_file_indicator()

# Chat input at bottom - handles both text and file
if prompt := st.chat_input("Type your message..."):
    handle_chat_input(prompt)
    st.rerun()

