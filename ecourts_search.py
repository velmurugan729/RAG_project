"""
ecourts_search.py
-----------------
eCourts India API integration for live court case status lookup.
Uses ecourtsindia.com API (requires ECOURTS_API_KEY in .env).
Sign up at: https://ecourtsindia.com

Falls back gracefully if key is not set.
"""

import os
import requests

ECOURTS_API_KEY  = os.getenv("ECOURTS_API_KEY", "")
ECOURTS_API_BASE = "https://api.ecourtsindia.com/v1"


def get_case_status_by_cnr(cnr_number: str) -> dict | None:
    """
    Fetch live case status from eCourts by CNR (Case Number Record).

    CNR format example: MHNS010012342016

    Returns dict with case details or None if unavailable.
    """
    if not ECOURTS_API_KEY:
        return {"error": "eCourts API key not configured. Add ECOURTS_API_KEY to .env", "configured": False}

    cnr = cnr_number.strip().upper()
    try:
        resp = requests.get(
            f"{ECOURTS_API_BASE}/case/cnr/{cnr}",
            headers={"Authorization": f"Bearer {ECOURTS_API_KEY}", "Accept": "application/json"},
            timeout=8,
        )
        if resp.status_code == 404:
            return {"error": f"Case {cnr} not found in eCourts database."}
        if resp.status_code != 200:
            return {"error": f"eCourts API error: HTTP {resp.status_code}"}

        data = resp.json()
        return {
            "cnr":           cnr,
            "case_type":     data.get("case_type", ""),
            "case_number":   data.get("case_number", ""),
            "filing_date":   data.get("filing_date", ""),
            "court":         data.get("court_name", ""),
            "district":      data.get("district_name", ""),
            "state":         data.get("state_name", ""),
            "petitioner":    data.get("petitioner_name", ""),
            "respondent":    data.get("respondent_name", ""),
            "advocate":      data.get("advocate_name", ""),
            "judge":         data.get("judge_name", ""),
            "status":        data.get("case_status", "Pending"),
            "decision_date": data.get("decision_date", ""),
            "next_date":     data.get("next_date", ""),
            "hearing_history": data.get("hearing_dates", []),
            "orders":        data.get("orders", []),
            "configured":    True,
        }

    except requests.RequestException as e:
        return {"error": f"eCourts API connection error: {e}"}


def search_cases_by_party(party_name: str, state: str = "", court: str = "") -> list[dict]:
    """Search cases by party/litigant name."""
    if not ECOURTS_API_KEY:
        return []
    try:
        params = {"party_name": party_name}
        if state:  params["state"]  = state
        if court:  params["court"]  = court
        resp = requests.get(
            f"{ECOURTS_API_BASE}/case/search/party",
            headers={"Authorization": f"Bearer {ECOURTS_API_KEY}"},
            params=params,
            timeout=8,
        )
        if resp.status_code != 200:
            return []
        return resp.json().get("cases", [])[:10]
    except Exception:
        return []
