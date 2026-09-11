"""Orchestrates the full RAG pipeline:
   ingestion:  PDF -> text -> chunks -> embeddings -> FAISS index (+ DB rows)
   query time: question -> embedding -> semantic search per accessible doc ->
               merge/rank top chunks -> LLM -> answer + citations
"""
import logging
from typing import List
from sqlalchemy.orm import Session

from app import models
from app.services.pdf_processor import extract_text_by_page, get_num_pages
from app.services.chunking import chunk_document
from app.services.embeddings import embed_texts, embed_query
from app.services import vector_store
from app.services.llm import generate_answer

logger = logging.getLogger("rag")


def ingest_document(db: Session, document: models.Document) -> None:
    """Runs the full ingestion pipeline for a freshly-uploaded document.
    Updates the document's status/error_message in place."""
    try:
        pages = extract_text_by_page(document.stored_path)
        document.num_pages = get_num_pages(document.stored_path)

        if not pages:
            document.status = "failed"
            document.error_message = "No extractable text found (document may be scanned/image-only)."
            db.commit()
            return

        chunk_records = chunk_document(pages)
        if not chunk_records:
            document.status = "failed"
            document.error_message = "Text extracted but chunking produced no chunks."
            db.commit()
            return

        # Save chunk text to the relational DB
        for record in chunk_records:
            db.add(models.Chunk(
                document_id=document.id,
                chunk_index=record.chunk_index,
                page_number=record.page_number,
                content=record.content,
            ))
        db.commit()

        # Embed + build the FAISS index (vector row order == chunk_index order)
        texts = [r.content for r in chunk_records]
        vectors = embed_texts(texts)
        vector_store.build_index(document.id, vectors)

        document.num_chunks = len(chunk_records)
        document.status = "ready"
        document.error_message = None
        db.commit()

    except Exception as e:
        logger.exception("Ingestion failed for document %s", document.id)
        document.status = "failed"
        document.error_message = str(e)
        db.commit()


def retrieve_relevant_chunks(db: Session, document_ids: List[int], question: str, top_k: int = 5):
    """Runs semantic search across the given documents and returns the globally
    top-k (document, chunk, score) results, sorted best-first."""
    query_vector = embed_query(question)

    all_hits = []
    for doc_id in document_ids:
        hits = vector_store.search(doc_id, query_vector, top_k=top_k)
        for chunk_index, score in hits:
            all_hits.append((doc_id, chunk_index, score))

    # Global rerank by score, take top_k overall
    all_hits.sort(key=lambda x: x[2], reverse=True)
    top_hits = all_hits[:top_k]

    results = []
    for doc_id, chunk_index, score in top_hits:
        chunk = (
            db.query(models.Chunk)
            .filter(models.Chunk.document_id == doc_id, models.Chunk.chunk_index == chunk_index)
            .first()
        )
        if chunk is None:
            continue
        doc = db.query(models.Document).filter(models.Document.id == doc_id).first()
        results.append({
            "document_id": doc_id,
            "filename": doc.filename if doc else "unknown",
            "page_number": chunk.page_number,
            "chunk_index": chunk_index,
            "content": chunk.content,
            "score": score,
        })
    return results


def answer_question(db: Session, document_ids: List[int], question: str, top_k: int = 5):
    hits = retrieve_relevant_chunks(db, document_ids, question, top_k=top_k)
    context_blocks = [h["content"] for h in hits]

    result = generate_answer(question, context_blocks)

    sources = [
        {
            "document_id": h["document_id"],
            "filename": h["filename"],
            "page_number": h["page_number"],
            "chunk_index": h["chunk_index"],
            "snippet": h["content"][:300] + ("..." if len(h["content"]) > 300 else ""),
            "score": round(h["score"], 4),
        }
        for h in hits
    ]

    return {
        "answer": result["answer"],
        "sources": sources,
        "fallback_used": result["fallback_used"],
    }
