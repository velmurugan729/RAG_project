"""
module4_multilingual.py — Module 4: Multilingual Analysis & Compliance Detection
---------------------------------------------------------------------------------
Detects user query language, translates non-English queries to English via Groq,
and flags compliance-related queries with relevant keywords.
"""

import os
from groq import Groq
from langdetect import detect, LangDetectException

_client = None

# Human-readable language names
LANG_NAMES = {
    "en": "English", "hi": "Hindi",    "ta": "Tamil",   "te": "Telugu",
    "ml": "Malayalam", "bn": "Bengali", "mr": "Marathi", "gu": "Gujarati",
    "kn": "Kannada",  "pa": "Punjabi",  "ur": "Urdu",    "or": "Odia",
    "as": "Assamese", "si": "Sinhala",  "ar": "Arabic",  "fr": "French",
    "de": "German",   "es": "Spanish",  "zh-cn": "Chinese", "ja": "Japanese",
    "ru": "Russian",  "pt": "Portuguese",
}

# Compliance / regulatory keywords
COMPLIANCE_KEYWORDS = [
    "compliance", "compliant", "regulation", "regulatory", "liable", "liability",
    "penalty", "fine", "violation", "breach", "audit", "data protection", "gdpr",
    "privacy policy", "anti-money laundering", "aml", "kyc", "sebi", "rbi",
    "fema", "pmla", "gst", "income tax", "notice", "show cause", "summons",
    "consumer protection", "legal notice", "contract breach", "arbitration",
    "ibc", "insolvency", "corporate governance", "due diligence",
]


def _get_client() -> Groq:
    global _client
    if _client is None:
        api_key = os.environ.get("GROQ_API_KEY", "")
        if not api_key:
            raise EnvironmentError("GROQ_API_KEY not set.")
        _client = Groq(api_key=api_key)
    return _client


def detect_language(text: str) -> dict:
    """
    Returns:
        {"code": str, "name": str, "is_english": bool}
    """
    try:
        code = detect(text[:500])  # use first 500 chars for speed
        return {
            "code":       code,
            "name":       LANG_NAMES.get(code, code.upper()),
            "is_english": code == "en",
        }
    except LangDetectException:
        return {"code": "en", "name": "English", "is_english": True}


def translate_to_english(
    text: str, source_lang: str, model: str = "llama-3.3-70b-versatile"
) -> str:
    """Translate text to English using Groq LLM."""
    lang_name = LANG_NAMES.get(source_lang, source_lang.upper())
    try:
        response = _get_client().chat.completions.create(
            model=model,
            messages=[{
                "role": "user",
                "content": (
                    f"Translate the following {lang_name} text to English. "
                    f"Return ONLY the English translation, no explanation:\n\n{text}"
                ),
            }],
            temperature=0.1,
            max_tokens=600,
        )
        return response.choices[0].message.content.strip()
    except Exception:
        return text  # fall back to original


def detect_compliance_issues(text: str) -> dict:
    """
    Keyword-based compliance detection.
    Returns:
        {"is_compliance_query": bool, "keywords_found": list[str], "flag": str|None}
    """
    lower = text.lower()
    hits  = [kw for kw in COMPLIANCE_KEYWORDS if kw in lower]
    return {
        "is_compliance_query": len(hits) > 0,
        "keywords_found":      hits[:5],
        "flag":                "COMPLIANCE_ALERT" if hits else None,
    }


def analyze(text: str, model: str = "llama-3.3-70b-versatile") -> dict:
    """
    Full multilingual analysis pipeline.
    Returns:
        {
            "original_text":      str,
            "detected_language":  dict,
            "translated_text":    str,  (same as original if English)
            "compliance":         dict,
        }
    """
    lang        = detect_language(text)
    translated  = text if lang["is_english"] else translate_to_english(text, lang["code"], model)
    compliance  = detect_compliance_issues(text + " " + translated)

    return {
        "original_text":     text,
        "detected_language": lang,
        "translated_text":   translated,
        "compliance":        compliance,
    }
