"""FAISS-backed vector store. One index file per document, persisted to disk.

Layout:
    {VECTOR_STORE_DIR}/doc_{document_id}.index      -> FAISS index (vectors only)
Chunk text/page numbers are kept in the relational DB (Chunk table); FAISS
only stores vectors, ordered so that row i corresponds to chunk_index i.
"""
import os
import faiss
import numpy as np
from typing import List, Tuple
from app.config import get_settings

settings = get_settings()
os.makedirs(settings.vector_store_dir, exist_ok=True)


def _index_path(document_id: int) -> str:
    return os.path.join(settings.vector_store_dir, f"doc_{document_id}.index")


def build_index(document_id: int, vectors: np.ndarray) -> None:
    """Creates (or overwrites) the FAISS index for a document. Uses inner-product
    search over normalized vectors, which is equivalent to cosine similarity."""
    dim = vectors.shape[1]
    index = faiss.IndexFlatIP(dim)
    index.add(vectors)
    faiss.write_index(index, _index_path(document_id))


def load_index(document_id: int):
    path = _index_path(document_id)
    if not os.path.exists(path):
        return None
    return faiss.read_index(path)


def delete_index(document_id: int) -> None:
    path = _index_path(document_id)
    if os.path.exists(path):
        os.remove(path)


def search(document_id: int, query_vector: np.ndarray, top_k: int = 5) -> List[Tuple[int, float]]:
    """Returns a list of (chunk_index, similarity_score), best first."""
    index = load_index(document_id)
    if index is None or index.ntotal == 0:
        return []
    query = np.expand_dims(query_vector, axis=0)
    scores, indices = index.search(query, min(top_k, index.ntotal))
    results = []
    for idx, score in zip(indices[0], scores[0]):
        if idx == -1:
            continue
        results.append((int(idx), float(score)))
    return results
