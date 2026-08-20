#!/bin/bash

echo "?? Stopping RAG Chatbot Application..."

# Stop Docker containers
docker-compose down --remove-orphans

# Deactivate Python venv if active
if [ -n "$VIRTUAL_ENV" ]; then
    deactivate
fi

echo "? All services stopped"
