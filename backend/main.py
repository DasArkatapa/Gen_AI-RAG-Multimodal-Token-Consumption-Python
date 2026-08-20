import os
import io
import json
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import logging

from langchain.text_splitter import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from modules.embeddings import get_embeddings
from modules.qdrant_client import QdrantVectorStore
from modules.llm import OpenRouterChat
from modules.prompt_builder import build_research_system_prompt

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(title="RAG Chatbot API", version="1.0.0")

# Initialize services
vector_store = QdrantVectorStore()
chat_service = None

# Configuration
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", 1000))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", 200))
RETRIEVAL_TOP_K = int(os.getenv("RETRIEVAL_TOP_K", 4))

# Pydantic models
class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    message: str
    history: Optional[List[ChatMessage]] = None

class ChatResponse(BaseModel):
    answer: str
    model_used: str
    sources: List[str]
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    total_tokens: Optional[int] = None

class UploadResponse(BaseModel):
    success: bool
    message: str
    chunks_count: int

class HealthResponse(BaseModel):
    status: str
    qdrant_connected: bool


@app.on_event("startup")
async def startup_event():
    """Initialize services on app startup."""
    global chat_service

    logger.info("Starting up RAG Chatbot API...")

    # Check for API key
    if not os.getenv("OPENROUTER_API_KEY"):
        raise RuntimeError(
            "OPENROUTER_API_KEY environment variable not set. "
            "Get a free key at https://openrouter.ai/keys and set it in your .env file."
        )

    # Connect to Qdrant
    try:
        vector_store.connect()
        vector_store.ensure_collection()
    except RuntimeError as e:
        logger.error(f"Failed to connect to Qdrant: {e}")
        raise

    # Initialize chat service
    try:
        chat_service = OpenRouterChat()
        logger.info(f"Chat service initialized with model: {chat_service.model}")
    except Exception as e:
        logger.error(f"Failed to initialize chat service: {e}")
        raise

    logger.info("? RAG Chatbot API ready!")


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    qdrant_ok = vector_store.health_check()
    return HealthResponse(
        status="healthy" if qdrant_ok else "degraded",
        qdrant_connected=qdrant_ok
    )


@app.post("/upload", response_model=UploadResponse)
async def upload_file(file: UploadFile = File(...)):
    """
    Upload and process a file (txt, pdf, or md).
    Chunks the file, embeds chunks, and stores in Qdrant.
    """
    try:
        # Read file content
        content = await file.read()
        file_ext = file.filename.split(".")[-1].lower()

        text = ""
        if file_ext == "pdf":
            pdf_reader = PdfReader(io.BytesIO(content))
            text = "\n".join(page.extract_text() for page in pdf_reader.pages)
        elif file_ext in ["txt", "md"]:
            text = content.decode("utf-8")
        else:
            raise HTTPException(status_code=400, detail="Unsupported file type. Use txt, pdf, or md.")

        if not text.strip():
            raise HTTPException(status_code=400, detail="File is empty.")

        # Chunk the text
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
        )
        chunks = splitter.split_text(text)

        if not chunks:
            raise HTTPException(status_code=400, detail="Could not split file into chunks.")

        logger.info(f"Split '{file.filename}' into {len(chunks)} chunks")

        # Get embeddings
        logger.info("Getting embeddings from OpenRouter...")
        embeddings = get_embeddings(chunks)

        # Upsert into Qdrant
        vector_store.upsert_chunks(chunks, embeddings, file.filename)

        return UploadResponse(
            success=True,
            message=f"Successfully uploaded '{file.filename}'",
            chunks_count=len(chunks)
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Upload error: {e}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Chat endpoint with RAG.
    Retrieves relevant documents, builds a RAG prompt, and returns LLM's answer.
    """
    try:
        if not request.message.strip():
            raise HTTPException(status_code=400, detail="Message cannot be empty.")

        # Get query embedding
        query_embedding = get_embeddings([request.message])[0]

        # Retrieve relevant chunks from Qdrant
        retrieved = vector_store.search(query_embedding, top_k=RETRIEVAL_TOP_K)

        if not retrieved:
            context = "(No relevant documents found in knowledge base.)"
            sources = []
        else:
            context = "\n---\n".join([f"[{i+1}]\n{text}" for i, (text, _) in enumerate(retrieved)])
            sources = [text[:100] + "..." if len(text) > 100 else text for text, _ in retrieved]

        # Build RAG prompt
        system_prompt = build_research_system_prompt(context)

        # Build message history
        messages = []
        if request.history:
            for msg in request.history:
                messages.append({
                    "role": msg.role,
                    "content": msg.content
                })

        # Add current message
        messages.append({
            "role": "user",
            "content": request.message
        })

        # Get response from OpenRouter
        logger.info(f"Sending chat request to OpenRouter (model: {chat_service.model})...")
        answer, model_used, usage = chat_service.chat(messages, system_prompt)

        return ChatResponse(
            answer=answer,
            model_used=model_used,
            sources=sources,
            input_tokens=usage.get("input_tokens"),
            output_tokens=usage.get("output_tokens"),
            total_tokens=usage.get("total_tokens"),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Chat error: {e}")
        raise HTTPException(status_code=500, detail=f"Chat failed: {str(e)}")


@app.post("/chat_image", response_model=ChatResponse)
async def chat_with_image(
    message: str = Form(...),
    history: Optional[str] = Form(None),
    image: UploadFile | None = File(None),
):
    """
    Chat endpoint that accepts an image attachment along with the text query.
    """
    try:
        if not message.strip() and image is None:
            raise HTTPException(status_code=400, detail="Message or image must be provided.")

        chat_history = []
        if history:
            try:
                chat_history = json.loads(history)
            except json.JSONDecodeError:
                raise HTTPException(status_code=400, detail="Invalid history format.")

        image_context = None
        if image is not None:
            image_context = f"Attached image file: {image.filename}."
            await image.read()  # read and discard; we only keep the fact an image was supplied

        query_embedding = get_embeddings([message])[0] if message.strip() else get_embeddings([image_context or ""])[0]
        retrieved = vector_store.search(query_embedding, top_k=RETRIEVAL_TOP_K)

        if not retrieved:
            context = "(No relevant documents found in knowledge base.)"
            sources = []
        else:
            context = "\n---\n".join([f"[{i+1}]\n{text}" for i, (text, _) in enumerate(retrieved)])
            sources = [text[:100] + "..." if len(text) > 100 else text for text, _ in retrieved]

        prompt_parts = [
            "You are a helpful assistant answering questions based on provided documents.",
            "",
            "CONTEXT:",
            context,
            "",
        ]

        if image_context:
            prompt_parts.extend([
                "IMAGE INPUT:",
                image_context,
                "",
                "Use the fact that an image was provided as extra context even if the image pixels are not directly available.",
                "",
            ])

        prompt_parts.extend([
            "Instructions:",
            "- Answer the user's question using ONLY the provided context.",
            "- If the context doesn't contain enough information to answer, say so clearly.",
            "- Be concise and direct.",
            "- Cite which context section (e.g., \"[1]\") you're referring to when relevant.",
        ])

        system_prompt = "\n".join(prompt_parts)

        messages = []
        if chat_history:
            for msg in chat_history:
                messages.append({
                    "role": msg["role"],
                    "content": msg["content"]
                })

        if message.strip():
            user_content = message
            if image_context:
                user_content += f"\n\n{image_context}"
            messages.append({
                "role": "user",
                "content": user_content
            })
        elif image_context:
            messages.append({
                "role": "user",
                "content": image_context
            })

        logger.info(f"Sending multimodal chat request to OpenRouter (model: {chat_service.model})...")
        answer, model_used, usage = chat_service.chat(messages, system_prompt)

        return ChatResponse(
            answer=answer,
            model_used=model_used,
            sources=sources,
            input_tokens=usage.get("input_tokens"),
            output_tokens=usage.get("output_tokens"),
            total_tokens=usage.get("total_tokens"),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Multimodal chat error: {e}")
        raise HTTPException(status_code=500, detail=f"Chat failed: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host=os.getenv("BACKEND_HOST", "0.0.0.0"),
        port=int(os.getenv("BACKEND_PORT", 8000)),
    )
