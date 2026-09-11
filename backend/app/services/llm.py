"""LLM call wrapper with graceful fallback if the API is unreachable / misconfigured."""
import logging
from typing import List, Dict
from app.config import get_settings

settings = get_settings()
logger = logging.getLogger("llm")

SYSTEM_PROMPT = (
    "You are an AI knowledge assistant. Answer the user's question using ONLY the "
    "provided context excerpts from their uploaded documents. "
    "If the context does not contain enough information to answer confidently, "
    "say so explicitly instead of guessing. "
    "Always be concise and cite which excerpt numbers you used, like [1], [2]."
)


def _build_user_prompt(question: str, context_blocks: List[str]) -> str:
    context_text = "\n\n".join(
        f"[{i+1}] {block}" for i, block in enumerate(context_blocks)
    )
    return (
        f"Context excerpts:\n{context_text}\n\n"
        f"Question: {question}\n\n"
        f"Answer using only the context above. Reference excerpt numbers in brackets."
    )


def generate_answer(question: str, context_blocks: List[str]) -> Dict:
    """Returns {"answer": str, "fallback_used": bool}."""
    if not context_blocks:
        return {
            "answer": (
                "I couldn't find any relevant information in your uploaded documents "
                "to answer this question. Try rephrasing, or upload a document that "
                "covers this topic."
            ),
            "fallback_used": True,
        }

    if not settings.openai_api_key:
        # Fallback path: no LLM configured -> return the most relevant excerpts directly
        # rather than failing the request outright.
        logger.warning("OPENAI_API_KEY not set — using extractive fallback instead of LLM generation.")
        return {
            "answer": _extractive_fallback(context_blocks),
            "fallback_used": True,
        }

    try:
        from openai import OpenAI
        client = OpenAI(api_key=settings.openai_api_key, base_url=settings.openai_base_url)
        response = client.chat.completions.create(
            model=settings.llm_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _build_user_prompt(question, context_blocks)},
            ],
            temperature=0.2,
            max_tokens=600,
        )
        answer = response.choices[0].message.content.strip()
        return {"answer": answer, "fallback_used": False}
    except Exception as e:
        logger.exception("LLM call failed, falling back to extractive answer: %s", e)
        return {
            "answer": _extractive_fallback(context_blocks),
            "fallback_used": True,
        }


def _extractive_fallback(context_blocks: List[str]) -> str:
    top = context_blocks[0]
    snippet = top[:500] + ("..." if len(top) > 500 else "")
    return (
        "(LLM unavailable — showing the most relevant excerpt found instead)\n\n"
        f"{snippet}"
    )
