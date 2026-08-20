import os
import requests
from typing import List


def get_embeddings(texts: List[str]) -> List[List[float]]:
    """
    Get embeddings from OpenRouter's embeddings API.
    
    Calls OpenRouter's /embeddings endpoint directly via requests.
    Batch input is supported - this is cheaper than one call per chunk.
    
    Note: if OpenRouter later lists a stable free embedding model, 
    swap OPENROUTER_EMBEDDING_MODEL in .env - no code change needed.
    """
    api_key = os.getenv("OPENROUTER_API_KEY")
    model = os.getenv("OPENROUTER_EMBEDDING_MODEL", "openai/text-embedding-3-small")
    
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY environment variable not set")
    
    response = requests.post(
        "https://openrouter.ai/api/v1/embeddings",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "input": texts,
        },
    )
    
    if response.status_code != 200:
        raise RuntimeError(f"OpenRouter embeddings API error: {response.text}")
    
    data = response.json()
    embeddings = [item["embedding"] for item in data["data"]]
    return embeddings
