#!/bin/bash

set -e

echo "?? Starting RAG Chatbot Application..."

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "? Docker is not running. Please start Docker Desktop and try again."
    exit 1
fi

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo "?? Creating .env file from .env.example..."
    cp backend/.env.example .env
    echo "??  Please edit .env and set your OPENROUTER_API_KEY before continuing."
    echo "   Get a free key at https://openrouter.ai/keys"
    exit 1
fi

# Check if API key is set
if grep -q "REPLACE_ME" .env; then
    echo "? OPENROUTER_API_KEY not configured. Please edit .env and set your API key."
    echo "   Get a free key at https://openrouter.ai/keys"
    exit 1
fi

echo "? Configuration OK"

# Start Docker containers
echo "?? Starting Docker containers (Qdrant + Backend)..."
docker-compose up -d

# Wait for backend to be ready
echo "? Waiting for services to be ready..."
for i in {1..30}; do
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        echo "? Backend is ready!"
        break
    fi
    if [ $i -eq 30 ]; then
        echo "? Backend did not start in time. Check logs: docker-compose logs backend"
        exit 1
    fi
    echo "  Attempt $i/30..."
    sleep 2
done

# Create Python venv for frontend
echo "?? Setting up Python environment for frontend..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
fi

# Activate venv and install frontend dependencies
if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "cygwin" ]]; then
    # Windows
    source venv/Scripts/activate
else
    # Unix/Linux/Mac
    source venv/bin/activate
fi

pip install -q -r frontend/requirements.txt

echo ""
echo "? Everything is ready!"
echo ""
echo "?? Services running:"
echo "  - Qdrant:   http://localhost:6333"
echo "  - Backend:  http://localhost:8000"
echo ""
echo "?? Starting Streamlit frontend..."
echo "  - Frontend will open in your browser at: http://localhost:8501"
echo ""
echo "To stop everything, run: ./stop.sh"
echo ""

streamlit run frontend/app.py
