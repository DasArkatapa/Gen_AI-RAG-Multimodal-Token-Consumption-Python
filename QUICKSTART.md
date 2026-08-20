# Quick Start

## TL;DR — Get Running in 5 Minutes

### 1. Prerequisites (one-time setup)
- Install Docker Desktop: https://docker.com/download
- Install Python 3.11+: https://python.org/downloads
- Get free OpenRouter key: https://openrouter.ai/keys

### 2. Configure
```bash
# Copy template to .env
cp backend/.env.example .env

# Edit .env and replace REPLACE_ME with your OpenRouter API key
# (Any text editor works)
```

### 3. Run
```bash
# On Mac/Linux
bash run.sh

# On Windows PowerShell
./run.sh
```

**That's it.** Browser opens automatically to http://localhost:8501

---

## What You Can Do Now

**Upload Page:**
1. Drag any .txt, .pdf, or .md file
2. Click "Upload"
3. See how many chunks it made

**Chat Page:**
1. Ask a question about your uploaded documents
2. Get an answer based only on those documents
3. See which AI model answered (changes each time)

---

## Stop Everything

```bash
./stop.sh
```

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| Docker not running | Open Docker Desktop app |
| "Address already in use" | Another app uses port 6333 or 8000. Kill it or edit `.env` |
| "OPENROUTER_API_KEY not configured" | Check `.env` doesn't have `REPLACE_ME` in it |
| Backend won't start | Check logs: `docker-compose logs backend` |
| Streamlit can't reach backend | Wait 10 more seconds, or restart: `./stop.sh && ./run.sh` |

---

## Next Steps

- Read `README.md` for full explanation (for non-tech users)
- Read `SMOKE_TEST.md` for manual API testing
- Read `IMPLEMENTATION_SUMMARY.md` for technical details
- Edit `.env` to try different models or tune chunking
- Upload real documents and chat

---

Done!
