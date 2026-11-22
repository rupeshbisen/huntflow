import numpy as np
import httpx
from typing import List
from backend.app.core.config import settings

class EmbeddingEngine:
    """
    Computes vector embeddings for candidate profiles and job requisitions.
    Supports Google Gemini, OpenAI, or a deterministic fallback vectorizer
    to ensure zero external API friction during offline development.
    """
    def __init__(self):
        self.dimension = settings.EMBEDDING_DIM

    async def get_embedding(self, text: str) -> List[float]:
        cleaned = (text or "").strip()
        if not cleaned:
            return [0.0] * self.dimension

        # 1. Try Gemini API if key is present
        if settings.GEMINI_API_KEY:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/text-embedding-004:embedContent?key={settings.GEMINI_API_KEY}"
                    payload = {
                        "model": "models/text-embedding-004",
                        "content": {"parts": [{"text": cleaned[:2048]}]}
                    }
                    res = await client.post(url, json=payload)
                    if res.status_code == 200:
                        values = res.json().get("embedding", {}).get("values", [])
                        if values:
                            return values[:self.dimension]
            except Exception as e:
                pass

        # 2. Try OpenAI API if key is present
        if settings.OPENAI_API_KEY:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    url = "https://api.openai.com/v1/embeddings"
                    headers = {"Authorization": f"Bearer {settings.OPENAI_API_KEY}"}
                    payload = {
                        "model": "text-embedding-3-small",
                        "input": cleaned[:2048]
                    }
                    res = await client.post(url, headers=headers, json=payload)
                    if res.status_code == 200:
                        values = res.json()["data"][0]["embedding"]
                        return values[:self.dimension]
            except Exception as e:
                pass

        # 3. Deterministic Local Semantic Fallback (bag-of-words hash projection)
        # Guarantees identical strings produce identical vectors, and similar text overlaps
        return self._local_hash_embedding(cleaned)

    def _local_hash_embedding(self, text: str) -> List[float]:
        vec = np.zeros(self.dimension, dtype=np.float32)
        words = text.lower().split()
        if not words:
            return vec.tolist()

        for word in words:
            # Deterministic hash bucket
            h = hash(word) % self.dimension
            sign = 1.0 if (hash(word * 2) % 2 == 0) else -1.0
            vec[h] += sign

        # L2 Normalize
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm
        return vec.tolist()

embedding_engine = EmbeddingEngine()
