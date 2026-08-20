# RAG Chatbot — A Minimal Full-Stack Application

## What Is This? (In Plain English)

Imagine a **personal assistant with perfect memory**. You feed it documents (PDFs, text files, Markdown), and it learns them by heart. Then you ask it questions, and instead of making stuff up, it actually reads what you taught it and answers based on *only* what's in those documents.

That's what this app does:

1. **?? The Memory Bank** (Qdrant) — A special database that remembers the *meaning* of every sentence you upload, not just the words. It's like a super-smart filing system.

2. **?? The Thinker** (FastAPI Backend) — A Python program that:
   - Takes your files and breaks them into bite-sized pieces
   - Converts those pieces to "semantic fingerprints" (embeddings) so the Memory Bank understands them
   - Stores everything in the Memory Bank
   - When you ask a question, it finds the most relevant pieces from the Memory Bank
   - Feeds those pieces to an AI (OpenRouter) that reads them and gives you an answer

3. **?? The Chat UI** (Streamlit) — A simple web interface where you upload files and chat. No tech skills needed — just drag, drop, type, and ask.

## Setup: Copy-Paste Commands

### Step 1: Install Prerequisites

**Windows:**
1. Install Docker Desktop: https://www.docker.com/products/docker-desktop
   - Run the installer, follow the wizard, restart your computer.
2. Install Python 3.11+: https://www.python.org/downloads/
   - Run the installer, **check "Add Python to PATH"**, click Install.

**Mac:**
```bash
# Install Homebrew (if not already installed)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install Docker Desktop
brew install --cask docker

# Install Python
brew install python@3.11
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get update
sudo apt-get install -y docker.io python3.11 python3.11-venv
sudo usermod -aG docker $USER
newgrp docker
```

### Step 2: Get Your Free OpenRouter API Key

1. Go to https://openrouter.ai/keys
2. Click "Create Key" (no credit card needed)
3. Copy the key that starts with `sk-or-v1-`

### Step 3: Configure the App

1. Open `.env.example` in this directory
2. Find the line: `OPENROUTER_API_KEY=sk-or-v1-REPLACE_ME`
3. Replace `REPLACE_ME` with your actual key from Step 2
4. Save the file as `.env` (same directory, remove the `.example` part)

### Step 4: Run the Application

**Windows (in PowerShell or Command Prompt):**
```powershell
./run.sh
```

**Mac/Linux (in Terminal):**
```bash
bash run.sh
```

What this does:
- ? Checks Docker is running
- ? Starts Qdrant (the memory bank) in a container
- ? Starts the FastAPI backend in a container
- ? Sets up Python for the Streamlit frontend
- ? Launches the Streamlit interface in your browser

**What you should see:**
- A browser window opens automatically (usually http://localhost:8501)
- Two pages in the sidebar: "Upload" and "Chat"
- Upload page: drag a file, click upload, see how many chunks it made
- Chat page: type a question, get an answer with sources

## How It Works (Slightly More Technical)

1. **Upload Flow:**
   - You pick a file ? `/upload` endpoint receives it
   - FastAPI chunks it using LangChain's `RecursiveCharacterTextSplitter`
   - Each chunk gets converted to a 1536-dimensional embedding via OpenRouter's `/embeddings` endpoint
   - All embeddings + original text ? stored in Qdrant

2. **Chat Flow:**
   - You ask a question ? `/chat` endpoint receives it
   - Your question also gets embedded
   - Qdrant does a **similarity search**: "which chunks are closest in meaning to this question?"
   - Top 4 chunks become "context"
   - A system prompt tells the LLM: "Here's context. Answer based ONLY on this."
   - OpenRouter's free-model router picks a random free LLM (cost: $0) and answers
   - The app tells you which LLM answered (it changes each time — that's the "free router" feature)

3. **Why This Architecture:**
   - **Qdrant** (Vector DB): Scales to millions of documents without slowing down
   - **FastAPI**: Clean, fast REST API that can grow
   - **OpenRouter**: No vendor lock-in, supports 100+ models, truly free tier
   - **Streamlit**: Zero JavaScript/frontend complexity, runs in 50 lines

## Troubleshooting

### "Docker is not running"
**Fix:** Open Docker Desktop (it's an app on your computer now). Wait 30 seconds for it to fully start, then run `./run.sh` again.

### "Address already in use: 0.0.0.0:6333"
**Fix:** Something else is using that port. Either:
- Kill whatever's using port 6333: `lsof -i :6333` (Mac/Linux) or `netstat -ano | findstr :6333` (Windows)
- Or edit `docker-compose.yml` and change `"6333:6333"` to `"6334:6333"` (and update `.env` to match)

### "OPENROUTER_API_KEY not configured"
**Fix:** Edit `.env` (not `.env.example`). Make sure it exists, has your key, and the key doesn't contain `REPLACE_ME`.

### "Error: No credit balance available"
**Fix:** You've hit the free tier limit. Either:
- Add $10+ to your OpenRouter account at https://openrouter.ai (unlocks 1,000 requests/day)
- Wait for tomorrow (free tier resets daily)
- See https://openrouter.ai/docs/models/free for current free models and limits

### "Backend logs show: Waiting for Qdrant to be ready"
**Fix:** Qdrant is slow to start. Give it 10-15 seconds, or check: `docker-compose logs qdrant`

### "Streamlit shows: Could not connect to backend at http://localhost:8000"
**Fix:** Backend didn't start. Check: `docker-compose logs backend`. Most common: API key not set or Docker ran out of disk.

## Stopping Everything

```bash
./stop.sh
```

This stops all Docker containers and deactivates the Python environment.

## Next Steps (Not Included Here)

- Authentication (who can upload/chat)
- User-specific collections (each user's own memory bank)
- Persistent chat history (save conversations)
- Better UI (React/Next.js instead of Streamlit)
- Audio input/output (voice chat)
- Multi-document retrieval fusion (combine multiple search strategies)
- Agentic workflows (let the LLM decide to search, analyze, and iterate)

## Architecture Diagram

```
???????????????????????????????????????????????????????????????
?                        Streamlit UI                         ?
?                   (localhost:8501)                          ?
???????????????????????????????????????????????????????????????
                       ? HTTP
                       ?
          ????????????????????????????
          ?     FastAPI Backend      ?
          ?   (localhost:8000)       ?
          ?                          ?
          ?  /upload  /chat /health  ?
          ????????????????????????????
                   ?      ?
           ?????????      ????????????
           ?                         ?
           ?                         ?
    ??????????????????      ????????????????????
    ?  OpenRouter    ?      ?   Qdrant Vector  ?
    ?  (Free Chat    ?      ?   DB             ?
    ?   + Embeddings)?      ? (localhost:6333) ?
    ??????????????????      ????????????????????
```

## File Structure

```
GenAi_Project_With_Python/
??? backend/
?   ??? main.py                 # FastAPI application
?   ??? requirements.txt         # Python dependencies
?   ??? .env.example             # Environment template
?   ??? Dockerfile               # Container definition
?   ??? modules/
?       ??? embeddings.py        # OpenRouter embeddings helper
?       ??? qdrant_client.py     # Vector store wrapper
?       ??? llm.py               # OpenRouter chat wrapper
??? frontend/
?   ??? app.py                  # Streamlit application
?   ??? requirements.txt         # Frontend dependencies
??? docker-compose.yml           # Start Qdrant + Backend
??? run.sh                       # One-command startup
??? stop.sh                      # One-command shutdown
??? .env.example                 # Configuration template
??? README.md                    # This file
```

## Environment Variables Explained

| Variable | Default | What It Does |
|----------|---------|------|
| `OPENROUTER_API_KEY` | *required* | Your OpenRouter API key |
| `OPENROUTER_CHAT_MODEL` | `openrouter/free` | Which LLM to use (leave as-is for free) |
| `OPENROUTER_EMBEDDING_MODEL` | `openai/text-embedding-3-small` | Which embedding model (this is cheap, ~$0.001 per 100 docs) |
| `QDRANT_HOST` | `localhost` | Where Qdrant is (or `qdrant` if using docker-compose) |
| `QDRANT_PORT` | `6333` | Qdrant REST API port |
| `QDRANT_COLLECTION_NAME` | `documents` | Name of your vector collection |
| `CHUNK_SIZE` | `1000` | Characters per text chunk (tune down for short docs, up for long ones) |
| `CHUNK_OVERLAP` | `200` | Overlap between chunks (helps preserve context at boundaries) |
| `RETRIEVAL_TOP_K` | `4` | Number of similar chunks to pass to the LLM (more = more context, slower response) |

## Cost Estimate

- **Qdrant**: Free (open-source, runs locally)
- **OpenRouter chat (openrouter/free)**: Free ($0, 20 req/min, 50 req/day without credits)
- **OpenRouter embeddings (openai/text-embedding-3-small)**: ~$0.001 per 1M tokens (~200,000 docs)
- **Streamlit + FastAPI**: Free (open-source)

**Total for personal use: $0/month** (until you hit free tier limits, then ~$10 one-time purchase unlocks 1,000 req/day forever)

## License

MIT — use this as a starting point for anything.

---

**Questions?** Check the troubleshooting section above, or file an issue at the project repo.
