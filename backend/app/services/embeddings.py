"""Wraps a Sentence-Transformers model as a singleton so it's loaded once per process."""
from functools import lru_cache
from typing import List
import numpy as np
from app.config import get_settings

settings = get_settings()


@lru_cache
def get_embedding_model():
    # Imported lazily so the rest of the app can be tested/run without the
    # (fairly heavy) torch + sentence-transformers install being mandatory.
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(settings.embedding_model)


def embed_texts(texts: List[str]) -> np.ndarray:
    model = get_embedding_model()
    vectors = model.encode(texts, convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False)
    return vectors.astype("float32")


def embed_query(text: str) -> np.ndarray:
    return embed_texts([text])[0]
