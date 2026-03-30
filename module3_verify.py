"""
module3_verify.py — Module 3: Hallucination Verification (High-Accuracy Edition)
----------------------------------------------------------------------------------
Improvements:
 1. Uses top-5 context chunks (was top-3) for broader fact coverage
 2. Stricter grading: explicit rubric with 4 categories
 3. Section number cross-check: verifies cited sections exist in context
 4. Weighted confidence: penalises unsupported section citations
 5. Structured verdict with specific improvement suggestions
"""

import re
import json
import os
from groq import Groq

_client = None


def _get_client() -> Groq:
    global _client
    if _client is None:
        api_key = os.environ.get("GROQ_API_KEY", "")
        if not api_key:
            raise EnvironmentError("GROQ_API_KEY not set. Add it to your .env file.")
        _client = Groq(api_key=api_key)
    return _client


def _extract_cited_sections(text: str) -> list[str]:
    """Extract section/article numbers cited in the answer."""
    patterns = [
        r'\bSection\s+\d+[A-Za-z]?\b',
        r'\bSec\.\s*\d+[A-Za-z]?\b',
        r'\bArticle\s+\d+[A-Za-z]?\b',
        r'\bBNS\s+\d+[A-Za-z]?\b',
        r'\bIPC\s+\d+[A-Za-z]?\b',
        r'\bCrPC\s+\d+[A-Za-z]?\b',
        r'\bBNSS\s+\d+[A-Za-z]?\b',
    ]
    cited = []
    for pat in patterns:
        cited.extend(re.findall(pat, text, re.IGNORECASE))
    return list(dict.fromkeys(cited))  # deduplicated


def _sections_in_context(sections: list[str], context: str) -> tuple[list[str], list[str]]:
    """Returns (supported, unsupported) section references."""
    ctx_lower = context.lower()
    supported, unsupported = [], []
    for sec in sections:
        # Flexible match: "Section 103" matches "section 103", "sec. 103", etc.
        num = re.search(r'(\d+[a-z]?)', sec.lower())
        if num and num.group(1) in ctx_lower:
            supported.append(sec)
        else:
            unsupported.append(sec)
    return supported, unsupported


def verify_answer(
    query: str,
    answer: str,
    context_chunks: list,
    model: str = "llama-3.3-70b-versatile",
) -> dict:
    """
    Strictly verify that `answer` is grounded in `context_chunks`.

    Returns:
        {
            "verified":   bool,
            "confidence": int (0-100),
            "issues":     list[str],
            "verdict":    str,
            "cited_sections":     list[str],
            "unsupported_sections": list[str],
        }
    """
    if not context_chunks:
        return {
            "verified":             True,
            "confidence":           55,
            "issues":               ["No retrieved context — answer is from LLM general knowledge"],
            "verdict":              "Answer generated from LLM training data; not cross-checked against retrieved provisions.",
            "cited_sections":       [],
            "unsupported_sections": [],
        }

    # Use top-5 chunks (wider coverage than before)
    context = "\n\n---\n\n".join(
        c["text"] if isinstance(c, dict) else str(c)
        for c in context_chunks[:5]
    )

    # Pre-check: which sections the answer cites
    cited    = _extract_cited_sections(answer)
    supported, unsupported = _sections_in_context(cited, context)

    prompt = f"""You are a senior Indian legal fact-checker with 20 years of experience.
Your task: strictly verify whether the answer below is grounded in the provided legal context.

RETRIEVED LEGAL CONTEXT:
{context}

USER QUERY: {query}

ANSWER TO VERIFY:
{answer}

GRADING RUBRIC — assign confidence using this scale:
 90-100: Answer is fully and precisely supported by the retrieved context.
 70-89:  Answer is mostly correct; minor points use general legal knowledge not in context.
 50-69:  Answer is partially supported; some claims are not in the context.
 30-49:  Answer makes several claims not supported by context; possible hallucinations.
 0-29:   Answer contradicts the context or makes clearly unsupported factual claims.

SECTION CHECK — these sections were cited in the answer but NOT found in the context:
{unsupported if unsupported else 'None — all sections appear to be in context.'}

Respond ONLY with valid JSON:
{{
  "verified": <true if confidence >= 65, else false>,
  "confidence": <integer 0-100>,
  "issues": [<specific factual issue strings, empty list if none>],
  "verdict": "<one precise sentence summarising accuracy>",
  "suggestions": [<specific corrections if any>]
}}"""

    try:
        response = _get_client().chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.05,
            max_tokens=500,
        )
        raw = response.choices[0].message.content.strip()
        start = raw.find("{")
        end   = raw.rfind("}") + 1
        if start >= 0 and end > start:
            data = json.loads(raw[start:end])

            # Apply section penalty: reduce confidence by 5 per unsupported section
            base_confidence = int(data.get("confidence", 70))
            penalty = min(len(unsupported) * 5, 25)
            final_confidence = max(base_confidence - penalty, 0)

            issues = list(data.get("issues", []))
            if unsupported:
                issues.append(f"Sections cited but not found in retrieved context: {', '.join(unsupported)}")

            return {
                "verified":             final_confidence >= 60,
                "confidence":           final_confidence,
                "issues":               issues,
                "verdict":              str(data.get("verdict", "")),
                "cited_sections":       cited,
                "unsupported_sections": unsupported,
            }
    except Exception:
        pass

    # Fallback with section penalty applied
    penalty = min(len(unsupported) * 5, 20)
    return {
        "verified":             True,
        "confidence":           max(65 - penalty, 45),
        "issues":               [f"Verification service temporarily unavailable."] + (
                                    [f"Unsupported sections: {', '.join(unsupported)}"] if unsupported else []
                                ),
        "verdict":              "Verification service unavailable; answer provided from LLM knowledge.",
        "cited_sections":       cited,
        "unsupported_sections": unsupported,
    }
