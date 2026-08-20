# Smoke Test Commands

Once the application is running (`./run.sh` completed successfully), use these commands to verify each component:

## 1. Health Check

Verify the backend is running and Qdrant is connected:

```bash
curl -X GET http://localhost:8000/health
```

**Expected response (200 OK):**
```json
{
  "status": "healthy",
  "qdrant_connected": true
}
```

---

## 2. Upload Test

Create a sample text file and upload it:

**Create sample file:**
```bash
# On Mac/Linux
cat > sample.txt << 'EOF'
The Earth orbits around the Sun. One complete orbit takes approximately 365.25 days.
The Moon orbits around the Earth approximately every 27.3 days.
The Sun is a star at the center of our solar system.
EOF

# On Windows (PowerShell)
@"
The Earth orbits around the Sun. One complete orbit takes approximately 365.25 days.
The Moon orbits around the Earth approximately every 27.3 days.
The Sun is a star at the center of our solar system.
"@ | Out-File -Encoding utf8 sample.txt
```

**Upload the file:**
```bash
curl -X POST http://localhost:8000/upload \
  -F "file=@sample.txt"
```

**Expected response (200 OK):**
```json
{
  "success": true,
  "message": "Successfully uploaded 'sample.txt'",
  "chunks_count": 2
}
```

---

## 3. Chat Test

Send a chat message to verify RAG is working:

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "How long does it take the Earth to orbit the Sun?",
    "history": null
  }'
```

**Expected response (200 OK):**
```json
{
  "answer": "According to the provided context, the Earth orbits around the Sun, and one complete orbit takes approximately 365.25 days.",
  "model_used": "meta-llama/llama-2-7b-chat:free",
  "sources": [
    "The Earth orbits around the Sun. One complete orbit takes approximately 365.25 days.",
    "The Moon orbits around the Earth approximately every 27.3 days.",
    "..."
  ]
}
```

*Note: The `model_used` will vary because `openrouter/free` auto-selects a random free model each time. This is expected.*

---

## 4. Frontend Test

Open your browser to http://localhost:8501 and:

1. **Upload Page:**
   - Click "?? Upload"
   - Drag or select `sample.txt`
   - Click "Upload"
   - Should show: "? Successfully uploaded 'sample.txt'" and chunk count

2. **Chat Page:**
   - Click "?? Chat"
   - Type: "How long does it take the Earth to orbit the Sun?"
   - Press Enter
   - Should see a response with sources cited

---

## If Any Test Fails

### Health check fails (Connection refused)
- Backend isn't running: `docker-compose logs backend`
- Qdrant isn't running: `docker-compose logs qdrant`
- Restart: `./stop.sh` then `./run.sh`

### Upload returns 422 or 500
- Check `.env` has `OPENROUTER_API_KEY` set (not `REPLACE_ME`)
- Check backend logs: `docker-compose logs backend`
- Make sure file is .txt, .pdf, or .md

### Chat returns 422 or 500
- No documents uploaded yet (upload `sample.txt` first)
- API key invalid or out of credits
- Check logs: `docker-compose logs backend`

### Streamlit can't connect to backend
- Backend port 8000 is in use: `lsof -i :8000` (Mac/Linux) or `netstat -ano | findstr :8000` (Windows)
- Change `BACKEND_PORT` in `.env` and restart

---

## All Tests Passed?

Congratulations! Your RAG chatbot is fully operational. You can now:

1. Upload real documents
2. Ask questions about them
3. Get answers based only on your documents
4. See which LLM answered (changes each time with `openrouter/free`)

Next steps:
- Tweak `CHUNK_SIZE` in `.env` if you have very short or very long documents
- Change `RETRIEVAL_TOP_K` to get more/fewer source chunks
- Pin a specific model in `OPENROUTER_CHAT_MODEL` if you prefer consistency over variety
