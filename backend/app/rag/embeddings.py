"""Reusable embedding service supporting batching, dimensional validation, and caching."""

import hashlib
import logging
from typing import List, Optional, Dict
from fastembed import TextEmbedding

from app.rag import config

logger = logging.getLogger("shopmate.rag.embeddings")


class EmbeddingService:
    """Production-grade embedding service wrapping FastEmbed with all-MiniLM-L6-v2."""

    _instance: Optional["EmbeddingService"] = None

    def __init__(self, model_name: Optional[str] = None):
        self.model_name = (
            model_name if model_name is not None else config.EMBEDDING_MODEL_NAME
        )
        self.dimension = config.EMBEDDING_DIMENSION
        self._cache: Dict[str, List[float]] = {}
        try:
            logger.info(f"Loading FastEmbed model: {self.model_name}")
            self._model = TextEmbedding(model_name=self.model_name)
        except Exception as e:
            logger.error(f"Failed to initialize TextEmbedding model '{self.model_name}': {e}")
            self._model = None

    @classmethod
    def get_instance(cls) -> "EmbeddingService":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def compute_hash(self, text: str) -> str:
        """Return SHA-256 hash of text for caching and change detection."""
        return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()

    def embed_text(self, text: str) -> List[float]:
        """Embed a single text string into a normalized dense vector."""
        if not text or not text.strip():
            raise ValueError("Cannot embed empty or whitespace-only text.")

        clean_text = text.strip()
        text_hash = self.compute_hash(clean_text)

        if text_hash in self._cache:
            return self._cache[text_hash]

        embeddings = self.embed_batch([clean_text])
        if not embeddings:
            raise RuntimeError(f"Embedding generator returned no vectors for text: {clean_text[:50]}...")

        vector = embeddings[0]
        self._cache[text_hash] = vector
        return vector

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Batch embed multiple text strings efficiently with dimension validation."""
        if not texts:
            return []

        if self._model is None:
            raise RuntimeError(
                f"Embedding model '{self.model_name}' is not loaded. Cannot generate embeddings."
            )

        cleaned_texts: List[str] = []
        for t in texts:
            if not t or not t.strip():
                raise ValueError("Encountered empty text in batch embedding request.")
            cleaned_texts.append(t.strip())

        try:
            # fastembed returns an iterator of numpy arrays
            raw_embeddings = list(self._model.embed(cleaned_texts, batch_size=config.RAG_BATCH_SIZE))
            results: List[List[float]] = []

            for i, emb in enumerate(raw_embeddings):
                vec = emb.tolist() if hasattr(emb, "tolist") else list(emb)
                if len(vec) != self.dimension:
                    raise ValueError(
                        f"Generated vector dimension mismatch: expected {self.dimension}, got {len(vec)}"
                    )
                results.append(vec)
                # Cache by hash
                h = self.compute_hash(cleaned_texts[i])
                self._cache[h] = vec

            return results
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"Error during batch embedding generation: {e}", exc_info=True)
            raise RuntimeError(f"Failed to generate embeddings: {str(e)}") from e


def get_embedding_service() -> EmbeddingService:
    """Return the global EmbeddingService singleton."""
    return EmbeddingService.get_instance()
