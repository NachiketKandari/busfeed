from __future__ import annotations

import re
import unicodedata

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Faq


def _normalize(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).lower()
    return re.sub(r"[^\w\s\u0900-\u097F]", " ", value)


def _tokens(value: str) -> set[str]:
    return {token for token in _normalize(value).split() if len(token) > 2}


def answer_for(faq: Faq, language: str) -> str:
    if language == "hi":
        return faq.answer_hi
    if language == "mr":
        return faq.answer_mr
    return faq.answer_en


def find_faq(db: Session, query: str, language: str) -> dict | None:
    normalized_query = f" {_normalize(query)} "
    query_tokens = _tokens(query)
    best: tuple[float, Faq] | None = None

    for faq in db.scalars(select(Faq)).all():
        score = 0.0
        for keyword in faq.keywords or []:
            if _normalize(keyword) and _normalize(keyword) in normalized_query:
                score += 3.0
        score += len(query_tokens & _tokens(faq.question)) * 0.8
        if score > 0 and (best is None or score > best[0]):
            best = (score, faq)

    if not best:
        return None
    return {
        "id": best[1].id,
        "question": best[1].question,
        "answer": answer_for(best[1], language),
        "score": round(best[0], 2),
    }
