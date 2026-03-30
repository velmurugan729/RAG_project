"""
live_search.py — Live Indian Legal News & Case Fetcher
-------------------------------------------------------
Searches for recent Indian court judgments and legal news using DuckDuckGo.
Sources targeted: indiankanoon.org, livelaw.in, barandbench.com, sci.gov.in,
                  thehindu.com/law, indiacode.nic.in
"""

import re
import datetime
from typing import Optional

# ── Source priority — most authoritative first ────────────────────────────────
LEGAL_SOURCES = [
    "site:indiankanoon.org",
    "site:livelaw.in",
    "site:barandbench.com",
    "site:sci.gov.in",
    "site:verdictum.in",
    "site:latestlaws.com",
]

# ── Keywords that indicate the user wants recent/live cases ──────────────────
RECENCY_TRIGGERS = {
    "recent", "latest", "new", "current", "2024", "2025", "2026",
    "today", "this year", "this month", "now", "trending",
    "recently decided", "new judgment", "recent verdict", "new ruling",
    "सर्वोच्च न्यायालय", "हाल का", "ताजा",   # Hindi
}

TODAY_YEAR = datetime.date.today().year


def is_recency_query(query: str) -> bool:
    """
    Return True if we should search for live cases.
    We now default to True aggressively, UNLESS it's a purely generic definitional query.
    """
    q_lower = query.lower()
    
    # Generic stuff that does NOT need live search
    generic_starts = ["what is", "define", "meaning of", "explain", "who is", "how many"]
    for g in generic_starts:
        if q_lower.startswith(g) and len(q_lower.split()) < 6:
            # But if they ask for "latest" inside a generic query, trigger it
            if any(t in q_lower for t in RECENCY_TRIGGERS):
                return True
            return False
            
    # For everything else (scenario, section number, case name), fetch latest live cases
    return True


def search_live_cases(query: str, max_results: int = 5) -> list[dict]:
    """
    Search for recent Indian legal cases and news.
    Returns a list of dicts:
      {"title": str, "snippet": str, "url": str, "source": str, "date": str}
    """
    try:
        from duckduckgo_search import DDGS
    except ImportError:
        return [{"title": "Live search unavailable",
                 "snippet": "Install duckduckgo-search: pip install duckduckgo-search",
                 "url": "", "source": "", "date": ""}]

    # Build targeted search query
    source_filter = " OR ".join(LEGAL_SOURCES[:4])
    search_query  = (
        f"{query} India Supreme Court High Court judgment {TODAY_YEAR} "
        f"({source_filter})"
    )

    results = []
    try:
        with DDGS() as ddgs:
            raw = list(ddgs.text(
                search_query,
                region   = "in-en",
                safesearch = "off",
                max_results = max_results + 3,   # fetch extra, filter below
            ))
        for r in raw:
            url     = r.get("href", "")
            title   = r.get("title", "").strip()
            snippet = r.get("body", "").strip()
            if not title or not url:
                continue

            # Extract source domain label
            domain = re.search(r'https?://(?:www\.)?([^/]+)', url)
            source = domain.group(1) if domain else "web"

            # Extract year/date hint from snippet
            year_match = re.search(r'\b(20[12][0-9])\b', snippet)
            date_hint  = year_match.group(1) if year_match else str(TODAY_YEAR)

            results.append({
                "title":   title,
                "snippet": snippet[:400],
                "url":     url,
                "source":  source,
                "date":    date_hint,
            })

            if len(results) >= max_results:
                break

    except Exception as e:
        results = [{
            "title":   "Live search temporarily unavailable",
            "snippet": str(e)[:200],
            "url":     "",
            "source":  "",
            "date":    "",
        }]

    return results


def format_live_results_for_context(results: list[dict]) -> str:
    """Format live results as text to inject into the LLM context."""
    if not results:
        return ""
    lines = [f"## LIVE / RECENT CASES (as of {datetime.date.today().strftime('%d %b %Y')})"]
    for i, r in enumerate(results, 1):
        lines.append(
            f"[{i}] {r['title']} ({r['date']})\n"
            f"    {r['snippet']}\n"
            f"    Source: {r['url']}"
        )
    return "\n\n".join(lines)
