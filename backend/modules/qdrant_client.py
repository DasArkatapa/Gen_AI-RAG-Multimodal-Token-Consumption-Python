import os
import time
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from typing import List, Dict, Any, Tuple


class QdrantVectorStore:
    """
    Wrapper around Qdrant client for managing document embeddings and retrieval.
    """

    def __init__(self, host: str = None, port: int = None, collection_name: str = None):
        self.host = host or os.getenv("QDRANT_HOST", "localhost")
        self.port = port or int(os.getenv("QDRANT_PORT", 6333))
        self.collection_name = collection_name or os.getenv("QDRANT_COLLECTION_NAME", "documents")
        self.client = None
        self.default_vector_size = int(os.getenv("QDRANT_VECTOR_SIZE", 1536))
        self.vector_size = None

    def connect(self, max_retries: int = 5, retry_delay: int = 2):
        """Connect to Qdrant with retries."""
        for attempt in range(max_retries):
            try:
                self.client = QdrantClient(
                    host=self.host,
                    port=self.port,
                    timeout=10.0
                )
                # Test connection
                self.client.get_collections()
                print(f"? Connected to Qdrant at {self.host}:{self.port}")
                return
            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"Qdrant connection attempt {attempt + 1}/{max_retries} failed: {e}")
                    print(f"Retrying in {retry_delay}s...")
                    time.sleep(retry_delay)
                else:
                    raise RuntimeError(f"Failed to connect to Qdrant after {max_retries} attempts: {e}")

    def _get_collection_vector_size(self) -> int:
        collection_info = self.client.get_collection(collection_name=self.collection_name)
        if collection_info is None:
            raise RuntimeError(f"Collection '{self.collection_name}' not found")

        config = getattr(collection_info, "config", None)
        if config is None:
            raise RuntimeError(f"Unable to read config for collection '{self.collection_name}'")

        vectors = getattr(config, "vectors", None)
        if vectors is not None:
            size = getattr(vectors, "size", None)
            if size is not None:
                return size

        params = getattr(config, "params", None)
        if params is not None:
            vectors = getattr(params, "vectors", None)
            if vectors is not None:
                size = getattr(vectors, "size", None)
                if size is not None:
                    return size

        if isinstance(config, dict):
            vectors = config.get("vectors") or config.get("params", {}).get("vectors")
            if vectors is not None:
                size = getattr(vectors, "size", None) if not isinstance(vectors, dict) else vectors.get("size")
                if size is not None:
                    return size

        if isinstance(config, str):
            import re
            match = re.search(r"VectorParams\(.*?size=(\d+)", config)
            if match:
                return int(match.group(1))
            match = re.search(r"vectors=VectorParams\(.*?size=(\d+)", config)
            if match:
                return int(match.group(1))

        # Last resort: try the raw model dict if available
        raw = getattr(collection_info, "dict", None)
        if callable(raw):
            raw_dict = raw()
            config_obj = raw_dict.get("config") or raw_dict.get("params")
            if isinstance(config_obj, dict):
                vectors = config_obj.get("vectors")
                if vectors is not None:
                    size = vectors.get("size") if isinstance(vectors, dict) else getattr(vectors, "size", None)
                    if size is not None:
                        return size

        raise RuntimeError(
            f"Unable to read vector size for collection '{self.collection_name}' from config: {config}"
        )

    def ensure_collection(self):
        """Create collection if it doesn't exist."""
        if not self.client:
            raise RuntimeError("Not connected to Qdrant. Call connect() first.")

        collections = self.client.get_collections()
        collection_names = [col.name for col in collections.collections]

        if self.collection_name not in collection_names:
            self.vector_size = self.default_vector_size
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.vector_size,
                    distance=Distance.COSINE
                ),
            )
            print(f"? Created Qdrant collection '{self.collection_name}' with vector size {self.vector_size}")
        else:
            self.vector_size = self._get_collection_vector_size()
            if self.vector_size != self.default_vector_size:
                collection_info = self.client.get_collection(collection_name=self.collection_name)
                points_count = getattr(collection_info, "points_count", None)

                if points_count is None or points_count == 0:
                    print(
                        f"? Existing Qdrant collection '{self.collection_name}' has vector size {self.vector_size}, "
                        f"but current embeddings use {self.default_vector_size}. Recreating empty collection."
                    )
                    self.client.delete_collection(collection_name=self.collection_name)
                    self.client.create_collection(
                        collection_name=self.collection_name,
                        vectors_config=VectorParams(
                            size=self.default_vector_size,
                            distance=Distance.COSINE
                        ),
                    )
                    self.vector_size = self.default_vector_size
                    print(
                        f"? Recreated Qdrant collection '{self.collection_name}' with vector size {self.vector_size}"
                    )
                else:
                    raise RuntimeError(
                        f"Qdrant collection '{self.collection_name}' was created with vector size "
                        f"{self.vector_size}, but current embeddings use {self.default_vector_size}. "
                        f"Delete the existing collection or set QDRANT_VECTOR_SIZE={self.vector_size} to match the existing data, "
                        "then re-upload documents."
                    )
            else:
                print(
                    f"? Using existing Qdrant collection '{self.collection_name}' with vector size {self.vector_size}"
                )

    def upsert_chunks(self, chunks: List[str], embeddings: List[List[float]], file_name: str = "unknown"):
        """
        Upsert text chunks with their embeddings into Qdrant.

        Args:
            chunks: List of text chunks
            embeddings: List of embedding vectors
            file_name: Name of the source file (stored as metadata)
        """
        if not self.client:
            raise RuntimeError("Not connected to Qdrant. Call connect() first.")

        if len(chunks) != len(embeddings):
            raise ValueError("Number of chunks must match number of embeddings")

        if self.vector_size is None and embeddings:
            self.vector_size = len(embeddings[0])

        if embeddings and len(embeddings[0]) != self.vector_size:
            raise ValueError(
                f"Embedding dimension mismatch: expected {self.vector_size}, got {len(embeddings[0])}. "
                "If you changed OPENROUTER_EMBEDDING_MODEL after uploading documents, "
                "recreate the Qdrant collection or use a matching embedding model."
            )

        points = []
        for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
            point_id = int(time.time() * 1000000) + i  # Simple unique ID
            point = PointStruct(
                id=point_id,
                vector=embedding,
                payload={
                    "text": chunk,
                    "file_name": file_name,
                }
            )
            points.append(point)

        self.client.upsert(
            collection_name=self.collection_name,
            points=points,
        )
        print(f"? Upserted {len(chunks)} chunks into Qdrant")

    def search(self, query_embedding: List[float], top_k: int = 4) -> List[Tuple[str, float]]:
        """
        Search for similar documents using a query embedding.

        Returns:
            List of (text, similarity_score) tuples
        """
        if not self.client:
            raise RuntimeError("Not connected to Qdrant. Call connect() first.")

        if self.vector_size is not None and len(query_embedding) != self.vector_size:
            raise ValueError(
                f"Vector dimension error: expected dim {self.vector_size}, got {len(query_embedding)}. "
                "Use the same OPENROUTER_EMBEDDING_MODEL for queries and uploads, "
                "or recreate the Qdrant collection with the matching embedding dimension."
            )

        query_args = {
            "collection_name": self.collection_name,
            "query": query_embedding,
            "limit": top_k,
            "with_payload": True,
        }

        if hasattr(self.client, "search"):
            results = self.client.search(**query_args)
        else:
            results = self.client.query_points(**query_args)

        retrieved = []
        for point in results.points:
            payload = getattr(point, "payload", {}) or {}
            text = payload.get("text", "")
            score = getattr(point, "score", None)
            retrieved.append((text, score))

        return retrieved

    def health_check(self) -> bool:
        """Check if Qdrant is healthy and accessible."""
        if not self.client:
            return False
        try:
            self.client.get_collections()
            return True
        except Exception:
            return False
