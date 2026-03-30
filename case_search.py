"""
case_search.py
--------------
Semantic case similarity search using PostgreSQL + pgvector.
Replaces the previous FAISS implementation.
"""

import numpy as np
from sentence_transformers import SentenceTransformer
from pgvector.psycopg2 import register_vector
from db import get_conn

_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    return _model


def search_similar_cases(query: str, k: int = 3) -> list[dict]:
    """
    Return up to *k* past court cases most semantically similar to *query*.

    Each returned dict has keys:
        case_name, year, court, section, legal_principle, decision,
        url, citation, score, rank
    """
    model = _get_model()
    q_emb = model.encode([query], show_progress_bar=False)[0].astype(np.float32)

    try:
        with get_conn() as conn:
            register_vector(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT case_name, year, court, section,
                              legal_principle, decision, url, citation,
                              1 - (embedding <=> %s::vector) AS score
                       FROM cases
                       ORDER BY embedding <=> %s::vector
                       LIMIT %s""",
                    (q_emb, q_emb, k)
                )
                rows = cur.fetchall()
    except Exception as e:
        print(f"[case_search] DB error: {e}")
        return []

    results = []
    for rank, row in enumerate(rows, start=1):
        results.append({
            "case_name":       row[0] or "",
            "year":            row[1] or "",
            "court":           row[2] or "",
            "section":         row[3] or "",
            "legal_principle": row[4] or "",
            "decision":        row[5] or "",
            "url":             row[6] or "",
            "citation":        row[7] or "",
            "score":           max(0.0, round(float(row[8]) * 100, 1)),
            "rank":            rank,
        })
    return results


def print_cases(cases: list[dict]):
    if not cases:
        print("  (No similar cases found)")
        return
    SEP = "─" * 64
    print(f"\n📂 Similar Past Cases")
    print(SEP)
    for c in cases:
        print(f"[{c['rank']}] {c['case_name']}  ({c['year']})")
        print(f"    Court     : {c['court']}")
        print(f"    Section   : {c['section']}")
        print(f"    Principle : {c['legal_principle']}")
        print(f"    Decision  : {c['decision']}")
        print(f"    Relevance : {c['score']}%")
        print(SEP)
