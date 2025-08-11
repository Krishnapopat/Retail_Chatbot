import streamlit as st
import requests
import unicodedata
from datetime import datetime

# Configuration and setup
API_URL = "http://127.0.0.1:8000/chat/"

st.set_page_config(
    page_title="Retail Assistant",
    page_icon="🛍️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
    <style>
        .stButton button {
            background-color: #FF4B4B;
            color: white;
            border-radius: 20px;
            padding: 0.5rem 1rem;
            border: none;
        }
        .stButton button:hover {
            background-color: #e5eb3b;
        }
        .chat-container {
            border-radius: 10px;
            padding: 20px;
            margin: 10px 0;
        }
        .user-message {
            background-color: #f0f2f6;
            text-align: right;
        }
        .bot-message {
            background-color: #e8f4ff;
        }
        .st-emotion-cache-16idsys p {
            font-size: 1.1rem;
        }
    </style>
""", unsafe_allow_html=True)

# Sidebar with helpful information
with st.sidebar:
    st.title("💡 Help & Information")
    st.markdown("""
    ### How to use this chatbot:
    1. Type your question about products in the chat input
    2. Get instant responses about:
        - Product information
        - Price inquiries
        - Availability
        - Recommendations
    
    ### Tips:
    - Be specific in your questions
    - You can ask follow-up questions
    - Clear chat history using the button below
    """)
    
    if st.button("🗑️ Clear Chat History"):
        st.session_state.messages = []
        st.rerun()

# Main chat interface
st.title("🛍️ Retail Assistant")
st.markdown("*Your personal shopping helper - Ask me anything about our products!*")

# Initialize chat history
if "messages" not in st.session_state:
    st.session_state.messages = []

def clean_text(text):
    """Normalize and clean special characters."""
    return unicodedata.normalize("NFKD", text)

# Display chat history with improved styling
for message in st.session_state.messages:
    role = "user" if message["role"] == "user" else "assistant"
    with st.chat_message(role, avatar="🧑‍💻" if role == "user" else "🤖"):
        st.markdown(clean_text(message["content"]))

# User input with error handling
user_query = st.chat_input("Ask about products, prices, or get recommendations...")

if user_query:
    user_query = clean_text(user_query)
    st.session_state.messages.append({"role": "user", "content": user_query})
    
    with st.chat_message("user", avatar="🧑‍💻"):
        st.markdown(user_query)

    try:
        with st.spinner("Thinking... 💭"):
            response = requests.post(
                API_URL, 
                json={"query": user_query},
                timeout=15  # Add timeout
            )
            response.raise_for_status()  # Raise exception for bad status codes
            response_json = response.json()
            bot_response = response_json.get("response", "I'm not sure how to respond to that.")
    except requests.exceptions.Timeout:
        bot_response = "⚠️ Sorry, the request timed out. Please try again."
    except requests.exceptions.RequestException as e:
        bot_response = f"⚠️ Error: Could not connect to the server. {str(e)}"
    except Exception as e:
        bot_response = f"⚠️ An unexpected error occurred. Please try again later. Error: {str(e)}"

    bot_response = clean_text(bot_response)
    st.session_state.messages.append({"role": "bot", "content": bot_response})
    
    with st.chat_message("assistant", avatar="🤖"):
        st.markdown(bot_response)

# Footer
st.markdown("---")
st.markdown(
    """
    <div style='text-align: center; color: #666666; padding: 10px;'>
        <p>Retail Assistant v1.0 | Last updated: {}
        <br>Need help? Contact support@example.com</p>
    </div>
    """.format(datetime.now().strftime("%B %Y")),
    unsafe_allow_html=True
)