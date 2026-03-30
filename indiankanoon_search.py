"""
indiankanoon_search.py
----------------------
Search Indian Kanoon API for court judgments and legal documents.
Requires INDIANKANOON_API_TOKEN in .env (free for non-commercial/research use).
Sign up at: https://developer.indiankanoon.org/

Falls back gracefully if token is not set.
"""

import os
import json
import re
import requests
from typing import Optional

IK_API_BASE = "https://api.indiankanoon.org"
IK_TOKEN    = os.getenv("INDIANKANOON_API_TOKEN", "")

COURT_LABELS = {
    "supremecourt":           "Supreme Court",
    "delhi":                  "Delhi HC",
    "bombay":                 "Bombay HC",
    "calcutta":               "Calcutta HC",
    "madras":                 "Madras HC",
    "kerala":                 "Kerala HC",
    "karnataka":              "Karnataka HC",
    "allahabad":              "Allahabad HC",
    "gujarat":                "Gujarat HC",
    "rajasthan":              "Rajasthan HC",
    "punjabharyana":          "Punjab & Haryana HC",
    "andhra":                 "Andhra Pradesh HC",
    "telangana":              "Telangana HC",
    "orissa":                 "Orissa HC",
    "patna":                  "Patna HC",
    "gauhati":                "Gauhati HC",
    "chhattisgarh":           "Chhattisgarh HC",
    "jharkhand":              "Jharkhand HC",
    "uttarakhand":            "Uttarakhand HC",
    "himachal":               "HP HC",
    "manipur":                "Manipur HC",
    "meghalaya":              "Meghalaya HC",
    "tripura":                "Tripura HC",
    "sikkim":                 "Sikkim HC",
    "nat":                    "National Tribunal",
    "itat":                   "Income Tax AT",
    "ncdrc":                  "NCDRC",
    "armed":                  "Armed Forces Tribunal",
}


def _clean_snippet(html_snippet: str) -> str:
    """Strip HTML tags from Indian Kanoon snippet."""
    text = re.sub(r'<[^>]+>', '', html_snippet or '')
    return re.sub(r'\s+', ' ', text).strip()[:400]


def search_indiankanoon(
    query: str,
    k: int = 5,
    from_page: int = 0,
) -> list[dict]:
    """
    Search Indian Kanoon for judgments matching `query`.

    Returns list of dicts with:
        title, citation, court, date, snippet, url, source
    """
    if not IK_TOKEN:
        return []

    try:
        resp = requests.post(
            f"{IK_API_BASE}/search/",
            data={"formInput": query, "pagenum": from_page},
            headers={"Authorization": f"Token {IK_TOKEN}"},
            timeout=8,
        )
        if resp.status_code != 200:
            print(f"[Indian Kanoon] HTTP {resp.status_code}: {resp.text[:200]}")
            return []

        data = resp.json()
        results = []
        for doc in data.get("docs", [])[:k]:
            tid     = str(doc.get("tid", ""))
            title   = doc.get("title", "Unknown")
            court   = COURT_LABELS.get(doc.get("docsource", "").lower(), doc.get("docsource", "Court"))
            date    = doc.get("publishdate", "")
            snippet = _clean_snippet(doc.get("headline", ""))
            url     = f"https://indiankanoon.org/doc/{tid}/" if tid else ""
            citation = doc.get("citation", "")

            results.append({
                "title":    title,
                "citation": citation,
                "court":    court,
                "date":     date,
                "snippet":  snippet,
                "url":      url,
                "source":   "Indian Kanoon",
            })
        return results

    except requests.RequestException as e:
        print(f"[Indian Kanoon] Request error: {e}")
        return []
    except Exception as e:
        print(f"[Indian Kanoon] Unexpected error: {e}")
        return []


def format_ik_for_context(results: list[dict]) -> str:
    """Format Indian Kanoon results as context text for the LLM."""
    if not results:
        return ""
    lines = ["📚 INDIAN KANOON — AUTHORITATIVE CASE LAW:"]
    for i, r in enumerate(results, 1):
        lines.append(
            f"\n[{i}] {r['title']} ({r['date']})\n"
            f"    Court: {r['court']}"
            + (f" | Citation: {r['citation']}" if r['citation'] else "")
            + f"\n    {r['snippet']}"
            + (f"\n    Source: {r['url']}" if r['url'] else "")
        )
    return "\n".join(lines)
