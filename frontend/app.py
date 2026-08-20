import json
import streamlit as st
import requests
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv("../.env")

# Configuration
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

# Page config
st.set_page_config(page_title="RAG Chatbot", layout="wide")

# Sidebar for navigation
page = st.sidebar.radio("Navigation", ["?? Upload", "?? Chat"])

if page == "?? Upload":
    st.title("?? Upload Documents")
    st.markdown("Upload a text, PDF, or markdown file to build your knowledge base.")

    uploaded_file = st.file_uploader(
        "Choose a file",
        type=["txt", "pdf", "md"],
        help="Supported formats: .txt, .pdf, .md"
    )

    if uploaded_file is not None:
        if st.button("Upload", type="primary"):
            with st.spinner("Uploading and processing..."):
                try:
                    files = {"file": (uploaded_file.name, uploaded_file.getvalue())}
                    response = requests.post(f"{BACKEND_URL}/upload", files=files, timeout=60)

                    if response.status_code == 200:
                        data = response.json()
                        st.success(f"? {data['message']}")
                        st.info(f"?? Created {data['chunks_count']} chunks")
                    else:
                        st.error(f"Upload failed: {response.text}")
                except requests.exceptions.ConnectionError:
                    st.error(f"? Could not connect to backend at {BACKEND_URL}. Is the backend running?")
                except Exception as e:
                    st.error(f"? Error: {str(e)}")

elif page == "?? Chat":
    st.title("?? Chat with Your Documents")
    st.markdown("Ask questions about your uploaded documents and optionally attach an image.")

    # Initialize chat history in session state
    if "messages" not in st.session_state:
        st.session_state.messages = []

    # Display chat history
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if "model_used" in message:
                st.caption(f"?? Model: {message['model_used']}")
            if message.get("total_tokens") is not None:
                st.caption(
                    f"?? Tokens: input={message.get('input_tokens', '?')} "
                    f"output={message.get('output_tokens', '?')} "
                    f"total={message.get('total_tokens', '?')}"
                )
            if "sources" in message and message["sources"]:
                with st.expander("?? Sources"):
                    for i, source in enumerate(message["sources"], 1):
                        st.caption(f"{i}. {source}")

    image_file = st.file_uploader(
        "Attach an image to your question",
        type=["jpg", "jpeg", "png", "gif"],
        help="Optional image attachment for the assistant.",
    )

    if image_file is not None:
        st.image(image_file, caption="Attached image", use_container_width=True)

    # Chat input
    if prompt := st.chat_input("Ask a question about your documents..."):
        # Add user message to history
        st.session_state.messages.append({
            "role": "user",
            "content": prompt
        })

        # Display user message
        with st.chat_message("user"):
            st.markdown(prompt)
            if image_file is not None:
                st.caption(f"Attached image: {image_file.name}")

        # Get response from backend
        with st.spinner("Thinking..."):
            try:
                # Build history for API (last 10 messages for context)
                history = []
                for msg in st.session_state.messages[:-1][-10:]:
                    history.append({
                        "role": msg["role"],
                        "content": msg["content"]
                    })

                if image_file is not None:
                    files = {
                        "image": (image_file.name, image_file.getvalue(), image_file.type)
                    }
                    data = {
                        "message": prompt,
                        "history": json.dumps(history if history else None),
                    }
                    response = requests.post(
                        f"{BACKEND_URL}/chat_image",
                        data=data,
                        files=files,
                        timeout=60,
                    )
                else:
                    payload = {
                        "message": prompt,
                        "history": history if history else None
                    }
                    response = requests.post(
                        f"{BACKEND_URL}/chat",
                        json=payload,
                        timeout=60
                    )

                if response.status_code == 200:
                    data = response.json()

                    # Add assistant response to history
                    message_data = {
                        "role": "assistant",
                        "content": data["answer"],
                        "model_used": data["model_used"],
                        "sources": data["sources"],
                        "input_tokens": data.get("input_tokens"),
                        "output_tokens": data.get("output_tokens"),
                        "total_tokens": data.get("total_tokens"),
                    }
                    st.session_state.messages.append(message_data)

                    # Display assistant message
                    with st.chat_message("assistant"):
                        st.markdown(data["answer"])
                        st.caption(f"?? Model: {data['model_used']}")
                        if data.get("total_tokens") is not None:
                            st.caption(
                                f"?? Tokens: input={data.get('input_tokens', '?')} "
                                f"output={data.get('output_tokens', '?')} "
                                f"total={data.get('total_tokens', '?')}"
                            )

                        if data["sources"]:
                            with st.expander("?? Sources"):
                                for i, source in enumerate(data["sources"], 1):
                                    st.caption(f"{i}. {source}")
                else:
                    st.error(f"? Error: {response.text}")

            except requests.exceptions.ConnectionError:
                st.error(f"? Could not connect to backend at {BACKEND_URL}. Is the backend running?")
            except Exception as e:
                st.error(f"? Error: {str(e)}")

# Footer
st.markdown("---")
st.markdown("?? RAG Chatbot v1.0 | Powered by OpenRouter, LangChain, and Qdrant")
