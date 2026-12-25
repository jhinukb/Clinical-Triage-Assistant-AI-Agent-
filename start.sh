#!/bin/bash

export OLLAMA_MODEL="${OLLAMA_MODEL:-llama3.2:1b}"

# Point the app at the model running in this container
export AI_BASE_URL="http://localhost:11434/v1"
export AI_MODEL="$OLLAMA_MODEL"
export AI_API_KEY="ollama"

# Start Ollama in background
ollama serve &

# Download the model in the background so the page is reachable straight away
(
    until curl -s http://localhost:11434/api/tags > /dev/null 2>&1; do
        echo "Waiting for Ollama to start..."
        sleep 2
    done
    until ollama pull "$OLLAMA_MODEL"; do
        echo "Model download failed, retrying in 10 seconds..."
        sleep 10
    done
    echo "Model ready!"
) &

# Start Streamlit on the port the host assigns (Railway sets PORT)
exec streamlit run app.py --server.port "${PORT:-8501}" --server.address 0.0.0.0 --server.headless true
