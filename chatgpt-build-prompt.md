# PROMPT TO PASTE INTO CHATGPT

---

You are to build a complete, working, minimal full-stack RAG chatbot application. Output every file in full — no placeholders, no "add your code here", no omitted sections. This must run after following only the setup steps in the README, with zero additional coding from me.

## Before you write any code: verify against live docs

Package APIs and model IDs shift fast enough that your training data may already be stale. Before writing the backend, browse these pages and base your implementation on what they say **right now**, not on what you remember:

- `https://openrouter.ai/docs/api_reference/embeddings` — exact request/response shape for `/embeddings`
- `https://openrouter.ai/docs/guides/routing/routers/free-router` — exact usage of `openrouter/free`
- `https://openrouter.ai/docs/guides/community/langchain` — current recommended LangChain integration path (this may have changed since your training — check whether a dedicated `langchain-openrouter` package with a `ChatOpenRouter` class now exists as the primary path, with the older `ChatOpenAI(base_url=...)` override demoted to a fallback for older LangChain versions)
- `https://openrouter.ai/models?pricing=free` — current free model catalog (the specific `:free` model IDs rotate; don't hardcode one you haven't confirmed is live today)
- `https://qdrant.tech/documentation/quickstart/` and `https://python-client.qdrant.tech/` — current `qdrant-client` Python API (collection creation, upsert, and query call signatures occasionally change between versions)
- `https://python.langchain.com/docs/integrations/vectorstores/qdrant/` — current `langchain-qdrant` usage (the import path has moved before, e.g. between `langchain_community.vectorstores` and the dedicated `langchain-qdrant` package)

If anything below conflicts with what those pages currently say, follow the live docs and note the discrepancy in a short "deviations from this prompt" section at the end of your response.

## Reference snippets (confirmed working as of this prompt — verify before use per above)

**OpenRouter free chat router — raw shape:**
```python
import requests

response = requests.post(
    "https://openrouter.ai/api/v1/chat/completions",
    headers={
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    },
    json={
        "model": "openrouter/free",
        "messages": [{"role": "user", "content": "Hello!"}],
    },
)
data = response.json()
print(data["choices"][0]["message"]["content"])
print("Model actually used:", data["model"])  # openrouter/free picks randomly — surface this in the UI so the person can see which free model answered
```

**OpenRouter embeddings — raw shape (batch input supported):**
```python
import requests

response = requests.post(
    "https://openrouter.ai/api/v1/embeddings",
    headers={
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    },
    json={
        "model": "openai/text-embedding-3-small",
        "input": ["chunk one text", "chunk two text"],  # list = batch, cheaper than one call per chunk
    },
)
data = response.json()
embeddings = [item["embedding"] for item in data["data"]]
```

**LangChain + OpenRouter for chat — check docs first for which of these two is current:**
```python
# Path A — dedicated package (use if it exists per the docs check above)
from langchain_openrouter import ChatOpenRouter

model = ChatOpenRouter(
    model="openrouter/free",
    api_key=OPENROUTER_API_KEY,
)

# Path B — fallback override (works on any LangChain version, use if Path A's package isn't confirmed current)
from langchain_openai import ChatOpenAI

model = ChatOpenAI(
    model="openrouter/free",
    openai_api_key=OPENROUTER_API_KEY,
    openai_api_base="https://openrouter.ai/api/v1",
)
```

**Qdrant docker run (confirmed current — both ports required or the Python client hangs on gRPC):**
```bash
docker run -d --name qdrant \
  -p 6333:6333 -p 6334:6334 \
  -v "$(pwd)/qdrant_storage:/qdrant/storage:z" \
  --restart unless-stopped \
  qdrant/qdrant
```

## Architecture (fixed — do not deviate)

**3 pieces, all local, run via one script:**

1. **Vector DB — Qdrant**, running as a single Docker container (`docker run`, not a full compose stack, unless bundling with the backend makes compose cleaner — your call, but keep it to ONE `docker-compose.yml` if you do). Persist data to a local `./qdrant_storage` volume. Expose port 6333 (REST) and 6334 (gRPC) — both must be published or the Python client fails silently on gRPC.

2. **Backend — FastAPI (Python)**, using **LangChain** for orchestration, calling **OpenRouter** for both:
   - Chat completion (LLM) — use whichever LangChain integration path your docs check above confirms is current (dedicated `ChatOpenRouter` package, or `ChatOpenAI` pointed at OpenRouter's base URL `https://openrouter.ai/api/v1` as fallback). See "Reference snippets" above for both.
     - **Default chat model: `openrouter/free`** — this is OpenRouter's free-model auto-router, $0 cost, no credit card required. It auto-selects from whatever's currently in OpenRouter's free catalog (the free catalog rotates — models get added/delisted over time, this router handles that so we don't hardcode a model ID that might disappear).
     - The `/chat` API response includes a `model` field showing which free model actually answered (it's random each call). Surface this in the FastAPI `/chat` response and show it in the Streamlit chat UI (e.g. small caption under each assistant message) so it's not a silent mystery.
     - Make the model name configurable via `.env` (`OPENROUTER_CHAT_MODEL`), so it can be swapped for a specific `:free` model (e.g. `deepseek/deepseek-chat-v3-0324:free`) or a paid model later.
     - Note for free-tier limits: 20 requests/minute always; 50 requests/day if the account has never bought credits, 1,000/day after a one-time $10+ purchase (this cap persists even if balance later hits $0). Fine for a demo/personal app.
   - Embeddings — call OpenRouter's `/embeddings` endpoint directly (raw HTTP via `requests`, see reference snippet above), NOT through `langchain_openai.OpenAIEmbeddings`. Community reports (check current status, but treat as a known risk) show LangChain/LiteLLM-style embedding wrappers failing against OpenRouter with provider-mapping errors, because those wrappers assume an OpenAI-shaped provider prefix that OpenRouter's embeddings route doesn't follow the same way chat completions do. A small `get_embeddings(texts: list[str]) -> list[list[float]]` helper function using `requests` directly is simpler and more reliable than fighting a wrapper — wire it into the `langchain-qdrant` vectorstore's `embed_documents`/`embed_query` interface manually if the vectorstore requires an `Embeddings`-shaped object (a small adapter class implementing those two methods around the `requests` call is fine).
     - **Important:** unlike chat, OpenRouter does not have a stable free-tier embedding router equivalent to `openrouter/free`. Free embedding models on OpenRouter exist only sporadically and are not guaranteed to stay available (checked live — most `:free` inventory is chat/vision models; embeddings are usually paid, though extremely cheap: `openai/text-embedding-3-small` costs a fraction of a cent per upload).
     - **Default embedding model: `openai/text-embedding-3-small`** (cheap, reliable, well-supported on OpenRouter) — configurable via `.env` (`OPENROUTER_EMBEDDING_MODEL`).
     - Add a code comment in the embeddings module noting: "if OpenRouter later lists a stable free embedding model, swap OPENROUTER_EMBEDDING_MODEL in .env — no code change needed."

   Backend must expose two REST endpoints:
   - `POST /upload` — accepts a file (txt/pdf/md), chunks it (use LangChain's `RecursiveCharacterTextSplitter`), embeds each chunk via OpenRouter, and upserts into a Qdrant collection.
   - `POST /chat` — accepts a user message + optional chat history, retrieves top-k relevant chunks from Qdrant via similarity search, builds a RAG prompt, and returns the LLM's answer via OpenRouter.
   - Include a `/health` endpoint that checks Qdrant connectivity.

3. **Frontend — a simple Streamlit app** (simplest possible UI layer, avoids needing a separate JS build step) with exactly 2 pages:
   - **Page 1: Upload** — file uploader, calls `/upload`, shows success/failure and chunk count.
   - **Page 2: Chat** — a chat interface (message history + input box) that calls `/chat` and displays the conversation.

## Requirements for your output

1. **Full file tree** up front.
2. **Every file's complete contents** — backend (FastAPI app, requirements.txt, .env.example, Dockerfile if backend is containerized too), frontend (Streamlit app, requirements.txt), `docker-compose.yml` (Qdrant + optionally backend), and a top-level `run.sh` that:
   - checks Docker is running
   - starts Qdrant (and backend, if containerized)
   - creates a Python venv for whichever parts run locally (if any)
   - installs dependencies
   - starts the FastAPI backend (via uvicorn) if not containerized
   - starts the Streamlit frontend
   - prints the URLs to open at the end
3. A **`stop.sh`** to cleanly tear everything down.
4. A **README.md** written for a total beginner (non-technical, has never used Docker or a terminal before). It must:
   - explain in plain English what each of the 3 pieces does, using a simple analogy
   - give a numbered, copy-paste command list to install prerequisites (Docker Desktop, Python) with links
   - explain exactly where to get an OpenRouter API key and where to paste it (which file, which line)
   - give the exact commands to run the app (pointing to `run.sh`)
   - explain what "it's working" looks like (which URLs, what they should see)
   - include a troubleshooting section for the 5 most likely failure points (Docker not running, port already in use, missing API key, empty OpenRouter credits, Qdrant not ready yet when backend starts)
5. Use environment variables for all secrets/config (`OPENROUTER_API_KEY`, model names, Qdrant host/port, collection name) via a `.env` file, with a `.env.example` committed instead of `.env`.
6. Keep dependencies minimal: `fastapi`, `uvicorn`, `langchain`, `langchain-openai`, `langchain-qdrant`, `qdrant-client`, `python-multipart`, `pypdf`, `streamlit`, `requests`, `python-dotenv` — plus `langchain-openrouter` if your docs check confirms it's the current recommended package (drop `langchain-openai` from the chat path if so; keep it regardless for the embeddings call, since embeddings go through OpenRouter's raw `/embeddings` endpoint via `requests`, not through a LangChain chat wrapper — see reference snippet). Pin major versions loosely (e.g. `>=x.y,<x+1`), don't pin exact patch versions.
7. Add basic error handling: if `OPENROUTER_API_KEY` is missing, fail fast with a clear message. If Qdrant isn't reachable, the backend should retry a few times on startup before giving up.
8. Do NOT add authentication, user accounts, multi-tenancy, or any other feature beyond what's listed above. Keep this as small and readable as possible — I will extend it myself later.
9. At the very end, give me a single "smoke test" — one `curl` command for `/health`, one for `/upload` with a sample text file, one for `/chat` — so I can verify the backend works even before touching the UI.
10. Produce a **`.env.example`** with every variable pre-filled with a sensible default (not blank), following exactly this template:

```
# Get your key at https://openrouter.ai/keys (free, no card required)
OPENROUTER_API_KEY=sk-or-v1-REPLACE_ME

# Chat model — defaults to OpenRouter's free auto-router ($0 cost).
# Free catalog rotates; openrouter/free auto-picks a working free model.
# To pin a specific free model instead, use e.g. deepseek/deepseek-chat-v3-0324:free
OPENROUTER_CHAT_MODEL=openrouter/free

# Embedding model — OpenRouter has no stable free embedding router yet,
# so this defaults to a cheap paid model (fractions of a cent per upload).
OPENROUTER_EMBEDDING_MODEL=openai/text-embedding-3-small

# Qdrant connection (matches docker-compose.yml — don't change unless you
# also change the compose file)
QDRANT_HOST=localhost
QDRANT_PORT=6333
QDRANT_COLLECTION_NAME=documents

# Backend
BACKEND_HOST=0.0.0.0
BACKEND_PORT=8000

# RAG tuning
CHUNK_SIZE=1000
CHUNK_OVERLAP=200
RETRIEVAL_TOP_K=4
```

Build the entire thing now, in one response, in the order: file tree → all backend files → all frontend files → docker-compose.yml → run.sh → stop.sh → README.md → smoke test commands.
