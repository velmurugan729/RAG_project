"""
rag_core.py — Module 2: RAG Retrieval using PostgreSQL + pgvector
-----------------------------------------------------------------
Replaces FAISS with pgvector cosine similarity search.
All other logic (query expansion, reranking, deduplication) is unchanged.
"""

import os
import re
import numpy as np
from sentence_transformers import SentenceTransformer
from pgvector.psycopg2 import register_vector
from db import get_conn

# ── Lazy-loaded embedding model ───────────────────────────────────────────────
_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    return _model


# ── Comprehensive IPC → BNS 2023 cross-reference ─────────────────────────────
IPC_BNS_MAP = {
    "ipc 302":  "BNS Section 103 Murder",
    "ipc 304":  "BNS Section 105 Culpable Homicide",
    "ipc 304a": "BNS Section 106 Causing Death by Negligence",
    "ipc 307":  "BNS Section 109 Attempt to Murder",
    "ipc 308":  "BNS Section 110 Attempt to Culpable Homicide",
    "ipc 319":  "BNS Section 113 Hurt",
    "ipc 320":  "BNS Section 114 Grievous Hurt",
    "ipc 323":  "BNS Section 115 Voluntarily Causing Hurt",
    "ipc 325":  "BNS Section 116 Voluntarily Causing Grievous Hurt",
    "ipc 354":  "BNS Section 74 Assault on Woman with intent to outrage modesty",
    "ipc 354a": "BNS Section 75 Sexual Harassment",
    "ipc 376":  "BNS Section 63 Rape",
    "ipc 375":  "BNS Section 63 Rape definition",
    "ipc 377":  "BNS Section 377 Unnatural offences (decriminalised for consensual adults)",
    "ipc 378":  "BNS Section 303 Theft",
    "ipc 379":  "BNS Section 303 Punishment for Theft",
    "ipc 380":  "BNS Section 305 Theft in dwelling house",
    "ipc 390":  "BNS Section 309 Robbery",
    "ipc 391":  "BNS Section 310 Dacoity",
    "ipc 395":  "BNS Section 311 Punishment for Dacoity",
    "ipc 406":  "BNS Section 316 Criminal Breach of Trust",
    "ipc 415":  "BNS Section 316 Cheating",
    "ipc 420":  "BNS Section 316 Cheating and dishonestly inducing delivery of property",
    "ipc 425":  "BNS Section 324 Mischief",
    "ipc 441":  "BNS Section 329 Criminal Trespass",
    "ipc 447":  "BNS Section 329 Punishment for Criminal Trespass",
    "ipc 121":  "BNS Section 145 Waging War Against Government of India",
    "ipc 124a": "BNS Section 152 Sedition / Acts endangering sovereignty and integrity",
    "ipc 463":  "BNS Section 336 Forgery",
    "ipc 468":  "BNS Section 338 Forgery for the purpose of cheating",
    "ipc 471":  "BNS Section 340 Using as genuine a forged document",
    "ipc 141":  "BNS Section 189 Unlawful Assembly",
    "ipc 143":  "BNS Section 190 Being member of unlawful assembly",
    "ipc 147":  "BNS Section 191 Rioting",
    "ipc 149":  "BNS Section 190 Every member of unlawful assembly guilty",
    "ipc 499":  "BNS Section 356 Defamation",
    "ipc 500":  "BNS Section 356 Punishment for Defamation",
    "ipc 503":  "BNS Section 351 Criminal Intimidation",
    "ipc 506":  "BNS Section 351 Punishment for Criminal Intimidation",
    "ipc 107":  "BNS Section 45 Abetment",
    "ipc 120b": "BNS Section 61 Criminal Conspiracy",
    "ipc 34":   "BNS Section 3 Acts done by several persons in furtherance of common intention",
    "ipc 494":  "BNS Section 82 Bigamy",
    "ipc 498a": "BNS Section 85 Cruelty by husband or relatives of husband",
    "ipc 306":  "BNS Section 108 Abetment of suicide",
    "ipc 304b": "BNS Section 80 Dowry Death",
    "ipc 279":  "BNS Section 281 Rash driving or riding on public way",
    "ipc 363":  "BNS Section 137 Kidnapping",
    "ipc 366":  "BNS Section 139 Kidnapping abduction or inducing woman to compel marriage",
}

LEGAL_SYNONYMS = {
    "bail":              "bail application surety personal bond anticipatory bail default bail",
    "fir":               "FIR first information report complaint police station registration",
    "cheque bounce":     "cheque dishonour section 138 NI Act negotiable instruments",
    "harassment":        "harassment workplace sexual harassment POSH section 354A",
    "murder":            "murder culpable homicide BNS 103 IPC 302 punishment",
    "rape":              "rape sexual assault BNS 63 IPC 376 punishment",
    "theft":             "theft BNS 303 IPC 378 punishment property stolen",
    "cheating":          "cheating fraud BNS 316 IPC 420 dishonestly",
    "domestic violence": "domestic violence DV Act protection order maintenance",
    "divorce":           "divorce dissolution marriage HMA 13 mutual consent",
    "custody":           "child custody guardianship welfare best interest",
    "property":          "property dispute immovable registration sale deed",
    "consumer":          "consumer complaint forum NCDRC deficiency service",
    "cybercrime":        "cybercrime IT Act 2000 section 66 hacking identity theft",
    "accident":          "motor vehicle accident compensation MACT insurance claim",
    "pocso":             "POCSO child sexual abuse section 4 6 penetrative Assault",
    "ndps":              "narcotics NDPS drugs section 20 21 22 commercial quantity",
    "dowry":             "dowry death section 304B BNS 80 dowry harassment 498A",
    "fundamental rights":"fundamental rights article 14 19 21 22 constitution",
    "rti":               "RTI right to information public authority information officer",
    "writ":              "writ petition habeas corpus mandamus certiorari prohibition",
    "anticipatory bail": "anticipatory bail section 438 CrPC BNSS pre-arrest",
}

KEYWORD_LAW_MAP = {
    "it act":            "Information Technology Act 2000",
    "cyber":             "Information Technology Act 2000 Cyber Law Section 66",
    "data protection":   "Digital Personal Data Protection Act 2023",
    "pocso":             "Protection of Children from Sexual Offences Act 2012",
    "ndps":              "Narcotic Drugs and Psychotropic Substances Act 1985",
    "motor vehicle":     "Motor Vehicles Act 1988",
    "consumer":          "Consumer Protection Act 2019",
    "rti":               "Right to Information Act 2005",
    "gst":               "Goods and Services Tax Act 2017",
    "companies act":     "Companies Act 2013",
    "ibc":               "Insolvency and Bankruptcy Code 2016",
    "domestic violence": "Protection of Women from Domestic Violence Act 2005",
    "dowry":             "Dowry Prohibition Act 1961",
    "sc st":             "SC/ST Prevention of Atrocities Act 1989",
    "uapa":              "Unlawful Activities Prevention Act 1967",
    "pmla":              "Prevention of Money Laundering Act 2002",
    "fema":              "Foreign Exchange Management Act 1999",
    "arbitration":       "Arbitration and Conciliation Act 1996",
    "contract":          "Indian Contract Act 1872",
    "negotiable":        "Negotiable Instruments Act 1881",
    "cheque bounce":     "Negotiable Instruments Act 1881 Section 138",
    "environment":       "Environment Protection Act 1986",
    "copyright":         "Copyright Act 1957",
    "patent":            "Patents Act 1970",
    "trademark":         "Trade Marks Act 1999",
    "juvenile":          "Juvenile Justice Act 2015",
    "labour":            "Industrial Disputes Act 1947 Labour Laws",
    "epf":               "Employees Provident Fund Act 1952",
    "gratuity":          "Payment of Gratuity Act 1972",
    "minimum wage":      "Minimum Wages Act 1948",
    "income tax":        "Income Tax Act 1961",
    "corruption":        "Prevention of Corruption Act 1988",
    "posh":              "Sexual Harassment of Women at Workplace Act 2013",
    "sexual harassment": "POSH Act 2013 IPC 354A BNS 75",
    "maintenance":       "CrPC Section 125 BNSS maintenance wife children",
    "succession":        "Hindu Succession Act 1956",
    "will":              "Indian Succession Act 1925",
    "bail":              "CrPC Section 436 437 438 439 BNSS bail",
    "anticipatory bail": "CrPC Section 438 BNSS 482 anticipatory bail",
    "habeas corpus":     "Article 32 226 habeas corpus fundamental rights",
    "sedition":          "BNS Section 152 Sedition IPC 124A",
    "contempt":          "Contempt of Courts Act 1971 Article 129 215",
}


def _expand_query(query: str) -> tuple[str, str | None, list[str]]:
    q_lower = query.lower()
    ipc_mapping  = None
    law_contexts = []
    expansions   = [query]

    for ipc, bns in IPC_BNS_MAP.items():
        if re.search(r'\b' + re.escape(ipc.replace(" ", r"\s*")) + r'\b', q_lower):
            if ipc_mapping is None:
                ipc_mapping = f"{ipc.upper()} → {bns}"
            expansions.append(bns)

    for kw, act in KEYWORD_LAW_MAP.items():
        if kw in q_lower:
            law_contexts.append(act)
            expansions.append(act)

    for trigger, synonyms in LEGAL_SYNONYMS.items():
        if trigger in q_lower:
            expansions.append(synonyms)

    for sec in re.findall(r'\bbns\s*(?:section\s*)?(\d+[a-z]?)\b', q_lower):
        expansions.append(f"BNS Section {sec}")

    for art in re.findall(r'\barticle\s+(\d+[a-z]?)\b', q_lower):
        expansions.append(f"Article {art} Constitution of India fundamental rights")

    expanded    = " | ".join(dict.fromkeys(expansions))
    law_context = "; ".join(dict.fromkeys(law_contexts)) or None
    return expanded, ipc_mapping, law_context


def _cosine_rerank(query_emb: np.ndarray, chunk_texts: list[str]) -> list[float]:
    if not chunk_texts:
        return []
    model = _get_model()
    chunk_embs = model.encode(chunk_texts, batch_size=32, show_progress_bar=False)
    q = query_emb / (np.linalg.norm(query_emb) + 1e-10)
    return [float(np.dot(ce / (np.linalg.norm(ce) + 1e-10), q)) for ce in chunk_embs]


def _deduplicate(results: list[dict], threshold: float = 0.85) -> list[dict]:
    kept = []
    for r in results:
        words_a = set(r["text"].lower().split())
        if not any(
            len(words_a & set(k["text"].lower().split())) / max(len(words_a), len(set(k["text"].lower().split()))) > threshold
            for k in kept if words_a and set(k["text"].lower().split())
        ):
            kept.append(r)
    return kept


def search_legal_sections(query: str, k: int = 6) -> dict:
    """
    Retrieve the top-k most relevant legal sections from pgvector.
    Returns: { results, ipc_mapping, law_context, enhanced_query }
    """
    model = _get_model()
    expanded_query, ipc_mapping, law_context = _expand_query(query)

    # Encode expanded query
    q_emb = model.encode([expanded_query], show_progress_bar=False)[0].astype(np.float32)

    # Retrieve larger candidate pool (3× k) for reranking
    pool_size = k * 3
    try:
        with get_conn() as conn:
            register_vector(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT text, 1 - (embedding <=> %s::vector) AS cosine_score
                       FROM legal_chunks
                       ORDER BY embedding <=> %s::vector
                       LIMIT %s""",
                    (q_emb, q_emb, pool_size)
                )
                rows = cur.fetchall()
    except Exception as e:
        print(f"[rag_core] DB error: {e}")
        return {"results": [], "ipc_mapping": ipc_mapping,
                "law_context": law_context, "enhanced_query": expanded_query}

    if not rows:
        return {"results": [], "ipc_mapping": ipc_mapping,
                "law_context": law_context, "enhanced_query": expanded_query}

    candidates = [{"text": row[0], "score": float(row[1])} for row in rows]

    # Rerank by cosine against *original* query for intent alignment
    orig_emb = model.encode([query], show_progress_bar=False)[0]
    cosine_scores = _cosine_rerank(orig_emb, [c["text"] for c in candidates])
    for c, score in zip(candidates, cosine_scores):
        c["score"] = score

    candidates.sort(key=lambda x: x["score"], reverse=True)
    candidates = _deduplicate(candidates)[:k]

    results = [
        {"rank": i + 1, "text": c["text"][:1200], "score": round(c["score"], 4)}
        for i, c in enumerate(candidates)
    ]

    return {
        "results":        results,
        "ipc_mapping":    ipc_mapping,
        "law_context":    law_context,
        "enhanced_query": expanded_query,
    }
