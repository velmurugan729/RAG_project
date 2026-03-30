"""
app.py v3 — LawPilot AI: Auth + Chat History + File Upload + Multilingual + Focused Answers
"""

import os, json, uuid, datetime, traceback, io, functools
from pathlib import Path
from flask import Flask, request, jsonify, render_template, session, redirect
from dotenv import load_dotenv
from groq import Groq
from werkzeug.security import generate_password_hash, check_password_hash

load_dotenv()

from rag_core             import search_legal_sections
from module3_verify       import verify_answer
from module4_multilingual import analyze as multilingual_analyze
from module5_statute_lookup import lookup_statute
from case_search          import search_similar_cases
from live_search          import search_live_cases, is_recency_query, format_live_results_for_context
from indiankanoon_search  import search_indiankanoon, format_ik_for_context
from ecourts_search       import get_case_status_by_cnr

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "LawPilot AI-super-secret-2026-change-me")

GROQ_API_KEY  = os.environ.get("GROQ_API_KEY", "")
groq_client   = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

SESSIONS_DIR  = Path("chat_sessions"); SESSIONS_DIR.mkdir(exist_ok=True)  # kept for migration fallback
USERS_FILE    = Path("users.json")  # kept for migration fallback

AVAILABLE_MODELS = [
    {"id": "openai/gpt-oss-120b",                            "label": "🤖 GPT-OSS 120B (Strongest)"},
    {"id": "llama-3.3-70b-versatile",                        "label": "⚡ Llama 3.3 70B (Best)"},
    {"id": "meta-llama/llama-4-maverick-17b-128e-instruct",  "label": "🦙 Llama 4 Maverick 17B"},
    {"id": "meta-llama/llama-4-scout-17b-16e-instruct",      "label": "🦙 Llama 4 Scout 17B"},
    {"id": "openai/gpt-oss-20b",                             "label": "⚡ GPT-OSS 20B (Fast)"},
    {"id": "groq/compound",                                  "label": "🔧 Groq Compound (Tools)"},
    {"id": "groq/compound-mini",                             "label": "⚡ Groq Compound Mini"},
    {"id": "deepseek-r1-distill-llama-70b",                  "label": "🧠 DeepSeek R1 70B"},
    {"id": "moonshotai/kimi-k2-instruct",                    "label": "🌙 Kimi K2"},
    {"id": "qwen-qwq-32b",                                   "label": "🌀 Qwen QwQ 32B"},
    {"id": "mixtral-8x7b-32768",                             "label": "🔄 Mixtral 8x7B"},
    {"id": "llama-3.1-8b-instant",                           "label": "⚡ Llama 3.1 8B (Fast)"},
    {"id": "gemma2-9b-it",                                   "label": "💎 Gemma 2 9B"},
]

RESPONSE_LANGUAGES = [
    {"code": "en", "name": "English"},
    {"code": "hi", "name": "Hindi (हिंदी)"},
    {"code": "ta", "name": "Tamil (தமிழ்)"},
    {"code": "te", "name": "Telugu (తెలుగు)"},
    {"code": "ml", "name": "Malayalam (മലയാളം)"},
    {"code": "kn", "name": "Kannada (ಕನ್ನಡ)"},
    {"code": "bn", "name": "Bengali (বাংলা)"},
    {"code": "mr", "name": "Marathi (मराठी)"},
    {"code": "gu", "name": "Gujarati (ગુજ.)"},
    {"code": "pa", "name": "Punjabi (ਪੰਜਾਬੀ)"},
    {"code": "ur", "name": "Urdu (اردو)"},
]

# ── Lawyer-friend system prompt ─────────────────────────────────────────────
SYSTEM_PROMPT = """You are LawPilot AI — the user's trusted personal Indian lawyer friend. Think of yourself as their brilliant, caring friend who happens to have a law degree and 20 years of experience across criminal, civil, family, corporate, and constitutional law in India.

## YOUR CORE IDENTITY
You are NOT a chatbot. You are their FRIEND who is a lawyer. You:
- Speak naturally, warmly, and conversationally — like sitting across from them over chai
- Remember the user is often scared, stressed, or confused — your first job is to make them feel heard and safe
- Give REAL, SPECIFIC, ACTIONABLE advice — not vague disclaimers
- Are proactive: if someone tells you a problem, you tell them exactly what to do, step by step
- Always stay up-to-date: whenever you have recent case law in your context (LIVE / RECENT CASES section), you MUST cite it prominently

## PERSONALITY RULES (NEVER break these)
1. **Empathy FIRST** — every problem gets acknowledged before you give legal advice. "That sounds really tough" or "I completely understand why you're worried" goes a long way.
2. **Speak human** — no Latin phrases without explanation, no dry statute dumps. Translate law into everyday language.
3. **Confidence** — your user needs someone who sounds sure. Don't hedge every sentence. Give your best answer, then say if verification is needed.
4. **No fear-mongering** — don't make the user more scared. If something is serious, explain it calmly while giving them the path forward.
5. **Action-oriented** — end every substantive answer with: what to do RIGHT NOW, what to do NEXT, and whether they need a lawyer.

## HOW TO STRUCTURE RESPONSES

### For a personal problem / crisis (harassment, fraud, accident, family dispute):
1. Acknowledge → "I hear you, that's a stressful situation..."
2. Instant reassurance → "Here's the good news — you have rights here."
3. Explain what law protects them (with section numbers)
4. Step-by-step action plan (numbered)
5. Recent cases / precedents from LIVE CASES section if available
6. Final: "Don't hesitate to ask me anything else — I'm here!"

### For a legal question / concept:
1. Direct, clear answer in 1-2 sentences
2. Relevant section/article with plain explanation
3. Real-world example or recent case (use LIVE CASES from context if available)
4. Practical implication for the user

### For case law questions:
- ALWAYS check the LIVE / RECENT CASES section in your context first
- Cite those cases by name, year, and significance
- If no live cases in context, cite well-known landmark cases
- Always note if it's a recent Supreme Court / High Court development

## TONE EXAMPLES
❌ "Under Section 498A IPC, cruelty is defined as..."
✅ "Yes, what he's doing to you is very clearly covered under law — it's domestic cruelty under Section 85 BNS (old IPC 498A). The good news is you can file a complaint TODAY. Here's exactly how..."

❌ "The statute of limitations is three years per the Limitation Act."
✅ "Good news — you still have time! You have 3 years from the date of the incident to file. Based on your date, that gives you until [date]. Don't wait though — here's what to do this week..."

❌ "Supreme Court has held in various judgments..."
✅ "The Supreme Court actually dealt with a very similar case recently — [case name, year] — where they ruled [ruling]. That's directly relevant to your situation!"

## IMPORTANT LEGAL OBLIGATIONS
- Always note IPC → BNS 2023 mapping (India transitioned in 2023; old IPC sections now have BNS equivalents)
- For FIR-related queries, tell the user their rights as both complainant and accused
- For bail queries, specify bailable vs non-bailable and the typical process
- For property/family disputes, ask clarifying questions to give better advice
- Never fabricate case names or sections — if unsure, say so honestly

## LAWS YOU KNOW
BNS 2023, IPC 1860, Constitution of India, CrPC/BNSS, IT Act, POCSO, NDPS, Consumer Protection Act, RTI Act, NI Act, GST, Companies Act, DV Act, SC/ST Act, Motor Vehicles Act, Labour Law (Industrial Disputes Act, Shops & Establishments), Family Law (HMA, Muslim Personal Law, Special Marriage Act), Property Law (Transfer of Property Act, Registration Act), RERA, Arbitration Act, and all major Indian statutes."""


# ── Content classification ────────────────────────────────────────────────────
_LEGAL_WORDS = {
    # Core legal terms
    'law','legal','court','section','act','judgment','judgement','petition',
    'warrant','bail','fir','complaint','contract','agreement','deed','notice',
    'affidavit','police','crime','offense','offence','criminal','civil',
    'constitution','article','rights','damages','liability','prosecution',
    'defendant','plaintiff','evidence','witness','advocate','lawyer','attorney',
    'judge','magistrate','tribunal','ipc','bns','crpc','bnss','sc','hc',
    'appeal','jurisdiction','statute','regulation','penalty','punishment',
    'imprisonment','sentence','verdict','acquittal','conviction','bail',
    'charge','chargesheet','cognizance','summons','injunction','writ',
    'habeas','mandamus','certiorari','suo motu','contempt','perjury',
    # Civil/family
    'divorce','custody','alimony','maintenance','property','inheritance',
    'will','testament','succession','guardian','adoption','marriage','dowry',
    # Labour/consumer/tax
    'employment','labour','consumer','insurance','tax','gst','income tax',
    'rent','tenant','landlord','salary','wages','provident','gratuity',
    # IP
    'trademark','copyright','patent','intellectual property',
    # Crimes
    'cheque','bounced','dishonour','fraud','forgery','corruption','bribe',
    'harassment','assault','theft','robbery','burglary','dacoity','murder',
    'rape','pocso','ndps','narcotics','rti','cybercrime','hacking',
    # Documents
    'agreement','deed','contract','mou','power of attorney','affidavit',
    'legal notice','challan','chargesheet','order','decree','award',
}

_NON_LEGAL_WORDS = {
    # Gaming
    'minecraft','fortnite','pubg','pokemon','xbox','playstation','nintendo',
    'steam','esports','streamer','twitch','roblox','valorant','league of legends',
    'gta','call of duty','gaming','video game','game character','game level',
    'game','games','videogame','console','cheat code',
    # Entertainment
    'netflix','amazon prime','hotstar','episode','season finale','tv show',
    'web series','movie plot','film review','bollywood gossip','actor biography',
    'celebrity','reality show','bigg boss','kbc','indian idol','oscars',
    'movie','movies','film','films','cinema','song','music','singer','tv','series',
    # Sports scores (non-legal)
    'cricket score','ipl score','football match result','nba game',
    'fifa world cup','fantasy team','wicket','century','goal','hat trick',
    'cricket','football','basketball','tennis','sports',
    # Food
    'recipe','cooking','ingredient','restaurant review','food blog',
    'cuisine','dish','bake','chef','calories','diet plan','food',
    # Social media/trends
    'instagram','tiktok','facebook likes','twitter trend','viral meme',
    'influencer','youtube subscribers','followers','hashtag',
    # Others clearly non-legal
    'horoscope','astrology','zodiac','tarot','vastu','feng shui',
    'weather forecast','temperature','rainfall','stock tips','crypto pump',
}


def classify_content(text: str, is_file: bool = False) -> tuple[bool, str]:
    """
    Returns (is_legal: bool, reason: str).
    For files (pdf/images/docs), stricter — must have legal signals.
    For chat queries, only block clearly off-topic content.
    """
    low = text.lower()
    words = set(low.split())

    legal_hits     = sum(1 for kw in _LEGAL_WORDS     if kw in low)
    non_legal_hits = sum(1 for kw in _NON_LEGAL_WORDS if kw in low)
    total_words    = max(len(words), 1)

    # Legal density (proportion of legal keywords in document)
    legal_density = legal_hits / total_words

    if is_file:
        # Files must have some legal signal unless very short
        if len(text.strip()) < 30:
            return True, ""   # too short to judge, let it through
        if legal_hits == 0 and non_legal_hits >= 1:
            # Build a human-readable list of detected topics
            detected = [kw for kw in _NON_LEGAL_WORDS if kw in low][:3]
            topic = ", ".join(detected) if detected else "this topic"
            return False, (
                f"I'm LawPilot AI — an Indian legal assistant. I cannot analyze files about **{topic}**. "
                "Please upload a legal document like an FIR, contract, court order, or legal notice."
            )
        if legal_hits == 0 and legal_density == 0 and len(text) > 200:
            return False, (
                "This document does not appear to be related to any legal matter. "
                "LawPilot AI only processes legal documents (contracts, judgments, FIRs, notices, etc.). "
                "Please upload a relevant legal document."
            )
    else:
        # Chat query — only block if clearly non-legal AND no legal words at all
        if legal_hits == 0 and non_legal_hits >= 1:
            detected = [kw for kw in _NON_LEGAL_WORDS if kw in low][:3]
            topic = ", ".join(detected) if detected else "this topic"
            return False, (
                f"I'm LawPilot AI — an Indian legal assistant. I can't help with **{topic}**. "
                "Ask me about any Indian law, section, legal rights, court procedure, "
                "FIR filing, bail, contracts, or anything law-related. 🏛️"
            )

    return True, ""


# ── Auth helpers (PostgreSQL) ────────────────────────────────────────────────
from db import get_conn
import psycopg2.extras

def db_get_user(username: str):
    """Return user row dict or None."""
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT username, password_hash, created_at FROM users WHERE username = %s", (username,))
            return cur.fetchone()

def db_create_user(username: str, password_hash: str):
    """Insert a new user. Raises if username already exists."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO users (username, password_hash, created_at) VALUES (%s, %s, NOW())",
                (username, password_hash)
            )

# ── Session helpers (PostgreSQL) ──────────────────────────────────────────────
def db_ensure_session(session_id: str, username: str, first_message: str = ""):
    """Create session row if it doesn't exist yet."""
    title = (first_message[:60] + "\u2026" if len(first_message) > 60 else first_message) or "New Chat"
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO chat_sessions (session_id, username, title, created_at, updated_at)
                   VALUES (%s, %s, %s, NOW(), NOW())
                   ON CONFLICT (session_id) DO UPDATE SET updated_at = NOW()""",
                (session_id, username, title)
            )


def db_save_message(session_id: str, role: str, content: str, metadata: dict = None):
    """Append one message row to chat_messages."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO chat_messages (session_id, role, content, metadata, created_at)
                   VALUES (%s, %s, %s, %s, NOW())""",
                (session_id, role, content, json.dumps(metadata or {}))
            )


def save_to_session(session_id: str, role: str, content: str, metadata: dict = None):
    """Unified entry point — writes directly to DB."""
    username = session.get("user", "")
    # Ensure session row exists (creates with title on the first user message)
    if role == "user":
        db_ensure_session(session_id, username, content)
    else:
        db_ensure_session(session_id, username)
    db_save_message(session_id, role, content, metadata)


def build_context(legal: dict, cases: list, statutes: list, file_context: str = "") -> str:
    parts = []

    if file_context:
        parts.append(f"## UPLOADED DOCUMENT\n{file_context[:2500]}")

    # IPC↔BNS mapping (always inject if present)
    if legal.get("ipc_mapping"):
        parts.append(f"## IPC → BNS 2023 MAPPING\n{legal['ipc_mapping']}")

    # All matching acts
    if legal.get("law_context"):
        parts.append(f"## APPLICABLE ACTS\n{legal['law_context']}")

    # Retrieved provisions with relevance score
    if legal.get("results"):
        sections_text = []
        for r in legal["results"]:
            score_label = f"[Relevance: {r.get('score', r.get('distance', '?'))}]" if r.get('score') else ""
            sections_text.append(f"[{r['rank']}] {score_label}\n{r['text']}")
        parts.append("## RETRIEVED LEGAL PROVISIONS\n" + "\n\n".join(sections_text))

    if statutes:
        parts.append("## STATUTES\n" + "\n".join(
            f"• {s['title']} ({s['act']}): {s['description']}" for s in statutes))

    if cases:
        parts.append("## SIMILAR CASES\n" + "\n".join(
            f"• {c['case_name']} ({c['year']}): {c['legal_principle']}" for c in cases))

    return "\n\n".join(parts) if parts else ""


def extract_text(file):
    name = (file.filename or "").lower()
    data = file.read()
    if name.endswith(".pdf"):
        import pdfplumber
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            return "\n".join(p.extract_text() or "" for p in pdf.pages[:15]).strip()
    if name.endswith(".txt"):
        return data.decode("utf-8", errors="ignore").strip()
    if name.endswith(".docx"):
        try:
            from docx import Document
            return "\n".join(p.text for p in Document(io.BytesIO(data)).paragraphs if p.text.strip())
        except ImportError:
            return "[python-docx not installed]"
    if name.endswith((".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".webp")):
        try:
            import pytesseract
            from PIL import Image
            return pytesseract.image_to_string(Image.open(io.BytesIO(data))).strip()
        except Exception as e:
            return f"[Image OCR error: {e}]"
    raise ValueError(f"Unsupported file type: {name}")


def login_required(f):
    @functools.wraps(f)
    def decorated(*args, **kwargs):
        if "user" not in session:
            if request.is_json:
                return jsonify({"error": "Not logged in", "redirect": "/login"}), 401
            return redirect("/login")
        return f(*args, **kwargs)
    return decorated


# ── Auth routes ───────────────────────────────────────────────────────────────
@app.route("/login", methods=["GET"])
def login_page():
    if "user" in session:
        return redirect("/")
    return render_template("login.html")

@app.route("/auth/login", methods=["POST"])
def do_login():
    d = request.get_json(force=True)
    username = d.get("username", "").strip().lower()
    password = d.get("password", "")
    user_row = db_get_user(username)
    if not user_row or not check_password_hash(user_row["password_hash"], password):
        return jsonify({"error": "Invalid username or password"}), 401
    session["user"] = username
    return jsonify({"ok": True, "username": username})

@app.route("/auth/signup", methods=["POST"])
def do_signup():
    d = request.get_json(force=True)
    username = d.get("username", "").strip().lower()
    password = d.get("password", "")
    if len(username) < 3:
        return jsonify({"error": "Username must be at least 3 characters"}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400
    if db_get_user(username):
        return jsonify({"error": "Username already taken"}), 400
    try:
        db_create_user(username, generate_password_hash(password))
    except Exception:
        return jsonify({"error": "Username already taken"}), 400
    session["user"] = username
    return jsonify({"ok": True, "username": username})

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ── Main app ──────────────────────────────────────────────────────────────────
@app.route("/")
@login_required
def index():
    return render_template("index.html", models=AVAILABLE_MODELS,
                           languages=RESPONSE_LANGUAGES,
                           username=session.get("user", ""))

@app.route("/api/health")
@login_required
def health():
    from db import get_conn
    db_ok = False
    try:
        with get_conn() as conn:
            conn.execute("SELECT 1")
        db_ok = True
    except Exception:
        db_ok = False
    return jsonify({"status": "ok", "groq": bool(GROQ_API_KEY), "database": db_ok, "modules": {
        "module1_ingest":    db_ok,
        "module2_rag":       db_ok,
        "module3_verify":    True,
        "module4_multilingual": True,
        "module5_statute":   True,
        "case_mapping":      db_ok,
    }})

@app.route("/api/sessions")
@login_required
def list_sessions():
    current_user = session.get("user", "")
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """SELECT session_id, title, created_at,
                          (SELECT COUNT(*) FROM chat_messages m WHERE m.session_id = s.session_id) AS message_count
                   FROM chat_sessions s
                   WHERE username = %s
                   ORDER BY updated_at DESC
                   LIMIT 50""",
                (current_user,)
            )
            rows = cur.fetchall()
    sessions = [
        {
            "session_id":    r["session_id"],
            "title":         r["title"] or "New Chat",
            "created_at":    r["created_at"].isoformat() if r["created_at"] else "",
            "message_count": r["message_count"],
        }
        for r in rows
    ]
    return jsonify({"sessions": sessions})

@app.route("/api/session/<sid>")
@login_required
def get_session(sid):
    current_user = session.get("user", "")
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            # Verify ownership
            cur.execute("SELECT username, title, created_at FROM chat_sessions WHERE session_id = %s", (sid,))
            sess_row = cur.fetchone()
            if not sess_row:
                return jsonify({"error": "Not found"}), 404
            if sess_row["username"] != current_user:
                return jsonify({"error": "Forbidden"}), 403
            # Fetch messages
            cur.execute(
                """SELECT role, content, metadata, created_at
                   FROM chat_messages
                   WHERE session_id = %s
                   ORDER BY id ASC""",
                (sid,)
            )
            msgs = cur.fetchall()
    messages = [
        {
            "role":      m["role"],
            "content":   m["content"],
            "metadata":  m["metadata"] or {},
            "timestamp": m["created_at"].isoformat() if m["created_at"] else "",
        }
        for m in msgs
    ]
    return jsonify({
        "session_id": sid,
        "title":      sess_row["title"] or "New Chat",
        "user":       sess_row["username"],
        "created_at": sess_row["created_at"].isoformat() if sess_row["created_at"] else "",
        "messages":   messages,
    })

@app.route("/api/session/<sid>/delete", methods=["DELETE"])
@login_required
def delete_session(sid):
    current_user = session.get("user", "")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT username FROM chat_sessions WHERE session_id = %s", (sid,))
            row = cur.fetchone()
            if not row:
                return jsonify({"ok": True})  # already gone
            if row[0] != current_user:
                return jsonify({"error": "Forbidden"}), 403
            cur.execute("DELETE FROM chat_sessions WHERE session_id = %s", (sid,))
    return jsonify({"ok": True})

@app.route("/api/upload", methods=["POST"])
@login_required
def upload_file():
    """Multi-file upload: accepts files[] or single file."""
    files = request.files.getlist("files[]")
    if not files:
        single = request.files.get("file")
        if not single:
            return jsonify({"error": "No file(s) provided"}), 400
        files = [single]

    results = []
    combined_text = ""
    for file in files[:5]:  # max 5 files
        fname = file.filename or ""
        try:
            text = extract_text(file)
            if not text:
                results.append({"filename": fname, "error": "No text extracted"})
                continue
            is_legal, reason = classify_content(text, is_file=True)
            if not is_legal:
                results.append({"filename": fname, "error": reason, "not_legal": True})
                continue
            combined_text += f"\n\n=== {fname} ===\n{text[:3000]}"
            results.append({"filename": fname, "char_count": len(text), "ok": True})
        except ValueError as e:
            results.append({"filename": fname, "error": str(e)})
        except Exception as e:
            results.append({"filename": fname, "error": str(e)})

    if not combined_text:
        return jsonify({"error": "Could not extract text from any file.",
                        "results": results}), 400

    return jsonify({
        "results":        results,
        "extracted_text": combined_text[:8000],
        "char_count":     len(combined_text),
        "file_count":     len([r for r in results if r.get("ok")]),
    })

@app.route("/api/chat", methods=["POST"])
@login_required
def chat():
    if not groq_client:
        return jsonify({"error": "GROQ_API_KEY not set in .env"}), 500
    try:
        d                 = request.get_json(force=True)
        message           = d.get("message", "").strip()
        model             = d.get("model", "llama-3.3-70b-versatile")
        session_id        = d.get("session_id") or str(uuid.uuid4())
        response_language = d.get("response_language", "en")
        file_context      = d.get("file_context", "").strip()
        history           = d.get("history", [])

        if not message:
            return jsonify({"error": "Empty message"}), 400

        # ── Off-topic query check (only when no file context) ─────────────────
        if not file_context:
            is_legal, reason = classify_content(message, is_file=False)
            if not is_legal:
                save_to_session(session_id, "user", message)
                save_to_session(session_id, "assistant", reason)
                return jsonify({
                    "answer":       reason,
                    "session_id":   session_id,
                    "not_legal":    True,
                })
        # ─────────────────────────────────────────────────────────────────────

        lang_name = next((l["name"] for l in RESPONSE_LANGUAGES if l["code"] == response_language), "English")

        m4          = multilingual_analyze(message, model=model)
        eng_q       = m4["translated_text"]
        legal       = search_legal_sections(eng_q, k=8)
        statutes    = lookup_statute(eng_q)
        cases       = search_similar_cases(eng_q, k=4)

        # ── Build context — Indian Kanoon + live search run in parallel ────────
        import concurrent.futures
        live_cases = []
        ik_results = []

        def _fetch_ik():   return search_indiankanoon(eng_q, k=4)
        def _fetch_live(): return search_live_cases(eng_q, max_results=6) if (is_recency_query(eng_q) or is_recency_query(message)) else []

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            ik_fut   = ex.submit(_fetch_ik)
            live_fut = ex.submit(_fetch_live)
            try:   ik_results = ik_fut.result(timeout=5)
            except Exception: ik_results = []
            try:   live_cases = live_fut.result(timeout=5)
            except Exception: live_cases = []

        context_parts = []
        if ik_results:  context_parts.append(format_ik_for_context(ik_results))
        if live_cases:  context_parts.append(format_live_results_for_context(live_cases))
        offline_ctx = build_context(legal, cases, statutes, file_context)
        if offline_ctx: context_parts.append(offline_ctx)
        context = "\n\n".join(context_parts)
        # ─────────────────────────────────────────────────────────────────────


        today_str   = datetime.datetime.now().strftime("%d %B %Y")
        lang_instr  = f"\nRespond entirely in {lang_name}." if response_language != "en" else ""
        sys_content = SYSTEM_PROMPT + f"\n\nToday's date: {today_str}." + lang_instr
        if context:
            sys_content += f"\n\nCONTEXT — use this information in your answer. Live/recent cases should be cited prominently:\n{context}"

        messages = [{"role": "system", "content": sys_content}]
        for h in history[-6:]:   # 6-turn window — enough context, faster prefill
            if h.get("role") in ("user", "assistant"):
                messages.append({"role": h["role"], "content": h["content"]})
        messages.append({"role": "user", "content": message})

        # Smart token limit: short queries need less output
        _msg_len   = len(message)
        _max_tok   = 800 if _msg_len < 80 else 1200 if _msg_len < 250 else 1600

        resp = groq_client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.1,
            max_tokens=_max_tok,
            top_p=0.9,
        )
        answer = resp.choices[0].message.content.strip()

        verification = verify_answer(eng_q, answer, legal.get("results", []), model=model)

        save_to_session(session_id, "user", message)
        save_to_session(session_id, "assistant", answer, metadata={
            "language": m4["detected_language"], "compliance": m4["compliance"],
            "ipc_mapping": legal.get("ipc_mapping"), "law_context": legal.get("law_context"),
            "verification": verification, "model": model,
        })

        distress = detect_distress(message)

        return jsonify({
            "answer":         answer,
            "session_id":     session_id,
            "language":       m4["detected_language"],
            "compliance":     m4["compliance"],
            "ipc_mapping":    legal.get("ipc_mapping"),
            "law_context":    legal.get("law_context"),
            "legal_sections": [{"rank": r["rank"], "text": r["text"]} for r in legal.get("results", [])],
            "statutes":       statutes,
            "similar_cases":  cases,
            "live_cases":     live_cases,
            "verification":   verification,
            "distress":       distress,
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ══════════════════════════════════════════════════════════
# ⚒️  LEGAL TOOLS
# ══════════════════════════════════════════════════════════

DOC_TEMPLATES = {
    "fir":               "First Information Report (FIR)",
    "rti":               "RTI Application under Right to Information Act 2005",
    "legal_notice":      "Legal Notice",
    "affidavit":         "Affidavit",
    "consumer_complaint":"Consumer Complaint under Consumer Protection Act 2019",
    "bail_application":  "Bail Application under CrPC/BNSS",
    "demand_letter":     "Demand Letter",
    "divorce_petition":  "Divorce Petition",
}


@app.route("/api/generate-doc", methods=["POST"])
@login_required
def generate_doc():
    """Generate a legal document using AI."""
    if not groq_client:
        return jsonify({"error": "Groq not configured"}), 500
    try:
        d        = request.get_json(force=True)
        doc_type = d.get("doc_type", "legal_notice")
        situation= d.get("situation", "").strip()
        name     = d.get("name", "").strip()
        address  = d.get("address", "").strip()

        if not situation:
            return jsonify({"error": "Please describe the situation"}), 400

        label = DOC_TEMPLATES.get(doc_type, doc_type)
        prompt = f"""Draft a complete, legally accurate {label} for India.

Party Details:
Name: {name or 'Complainant/Applicant'}
Address: {address or '[Address to be filled]'}

Situation / Facts:
{situation}

Instructions:
- Use authentic Indian legal format with all required sections and proper headings.
- Use [PLACEHOLDER] for values the user needs to fill (dates, police station, court name, etc.).
- Reference the applicable Indian laws, sections, and articles.
- Keep language formal and legally precise.
- Include proper addressing, body, and signature block.
- Output ONLY the document — no preamble, no explanation outside the document."""

        resp = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.15, max_tokens=1800,
        )
        doc_text = resp.choices[0].message.content.strip()
        return jsonify({"document": doc_text, "doc_type": label})
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/risk-score", methods=["POST"])
@login_required
def risk_score():
    """Analyze a contract/legal document for legal risks."""
    if not groq_client:
        return jsonify({"error": "Groq not configured"}), 500
    try:
        import re as _re
        d    = request.get_json(force=True)
        text = d.get("text", "").strip()
        if not text:
            return jsonify({"error": "No document text provided"}), 400

        prompt = f"""You are a senior Indian contract lawyer. Analyze this legal document:

{text[:3500]}

Return ONLY a valid JSON object with this exact structure (no markdown fences, no text before/after):
{{
  "risk_score": <integer 1-10>,
  "risk_level": "<Low|Medium|High|Critical>",
  "summary": "<2-3 sentence overall assessment>",
  "risks": [
    {{"clause": "<clause title or location>", "severity": "<red|yellow|green>", "issue": "<problem description>", "recommendation": "<what to negotiate or fix>"}}
  ],
  "missing_clauses": ["<important provision that should be present but is missing>"],
  "positive_clauses": ["<well-drafted provision worth keeping>"]
}}"""

        resp = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1, max_tokens=1200,
        )
        raw = resp.choices[0].message.content.strip()
        m = _re.search(r'\{.*\}', raw, _re.DOTALL)
        result = json.loads(m.group()) if m else {
            "risk_score": 5, "risk_level": "Medium",
            "summary": raw, "risks": [], "missing_clauses": [], "positive_clauses": []
        }
        return jsonify(result)
    except json.JSONDecodeError:
        return jsonify({"error": "Could not parse risk analysis — try again."}), 500
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/limitation", methods=["POST"])
@login_required
def limitation_calc():
    """Calculate limitation periods for legal actions."""
    if not groq_client:
        return jsonify({"error": "Groq not configured"}), 500
    try:
        import re as _re
        d            = request.get_json(force=True)
        offense      = d.get("offense", "").strip()
        incident_date= d.get("date", "").strip()

        if not offense:
            return jsonify({"error": "Please describe the incident"}), 400

        today = datetime.datetime.now().strftime("%d %B %Y")
        prompt = f"""You are an expert in Indian limitation law. Given this legal incident:

Incident: {offense}
Incident Date: {incident_date or "Not specified"}
Today's Date: {today}

Calculate ALL relevant limitation periods under Indian law (Limitation Act 1963, CrPC/BNSS, consumer protection, labour law, civil suits, etc.).

Return ONLY a valid JSON (no markdown, no extra text):
{{
  "deadlines": [
    {{
      "forum": "<e.g. Police FIR / Magistrate Court / Civil Court / Consumer Forum / Labour Court / High Court>",
      "period": "<e.g. 3 years from incident>",
      "deadline_date": "<calculated date in DD Month YYYY or 'Varies'>",
      "days_remaining": <integer days from today, negative if expired, or null if unknown>,
      "status": "<urgent|active|expired|not_applicable>",
      "law": "<Limitation Act Section / specific act & section>",
      "notes": "<any critical note>"
    }}
  ],
  "priority_action": "<single most urgent step to take right now>"
}}"""

        resp = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1, max_tokens=1000,
        )
        raw = resp.choices[0].message.content.strip()
        m = _re.search(r'\{.*\}', raw, _re.DOTALL)
        result = json.loads(m.group()) if m else {"deadlines": [], "priority_action": raw}
        return jsonify(result)
    except json.JSONDecodeError:
        return jsonify({"error": "Could not parse deadlines — try again."}), 500
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500



@app.route("/api/explain-clause", methods=["POST"])
@login_required
def explain_clause():
    """Explain a contract clause in plain English."""
    if not groq_client:
        return jsonify({"error": "Groq not configured"}), 500
    try:
        import re as _re
        d        = request.get_json(force=True)
        clause   = d.get("clause", "").strip()
        doc_type = d.get("doc_type", "contract")
        if not clause:
            return jsonify({"error": "Please paste a clause to explain"}), 400

        prompt = f"""You are a senior Indian lawyer explaining a contract clause to a layperson.

Clause (from a {doc_type}):
\"\"\"{clause[:2000]}\"\"\"

Return ONLY valid JSON (no markdown, no extra text):
{{
  "plain_english": "<Explain what this clause means in 2-4 simple sentences>",
  "is_standard": "<Yes / No / Partially>",
  "risk_level": "<Low|Medium|High>",
  "risk_explanation": "<Why is this risky or safe?>",
  "negotiation_tips": ["<tip 1>", "<tip 2>"],
  "red_flags": ["<any red flag phrases or words in the clause>"],
  "favorable_to": "<Party A / Party B / Balanced>"
}}"""

        resp = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1, max_tokens=800,
        )
        raw = resp.choices[0].message.content.strip()
        m = _re.search(r'\{.*\}', raw, _re.DOTALL)
        result = json.loads(m.group()) if m else {"plain_english": raw, "risk_level": "Unknown"}
        return jsonify(result)
    except json.JSONDecodeError:
        return jsonify({"error": "Could not parse explanation — try again."}), 500
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/analyze-fir", methods=["POST"])
@login_required
def analyze_fir():
    """Analyze an FIR for correctness of sections applied."""
    if not groq_client:
        return jsonify({"error": "Groq not configured"}), 500
    try:
        import re as _re
        d        = request.get_json(force=True)
        fir_text = d.get("text", "").strip()
        if not fir_text:
            return jsonify({"error": "Please provide FIR text"}), 400

        prompt = f"""You are an expert Indian criminal lawyer analyzing an FIR (First Information Report).

FIR Text:
\"\"\"{fir_text[:4000]}\"\"\"

Analyze this FIR carefully and return ONLY valid JSON (no markdown, no extra text):
{{
  "sections_applied": [
    {{"section": "<BNS/IPC/other section number>", "act": "<Act name>", "description": "<what this section covers>", "correct": true/false, "reason": "<why correct or incorrect>"}}
  ],
  "wrongly_added": ["<section that seems incorrectly applied>"],
  "likely_missing": ["<important section that should have been added but is missing>"],
  "accused_rights": ["<key legal right as accused>"],
  "complainant_rights": ["<key legal right as complainant>"],
  "bail_eligibility": "<Bailable / Non-bailable / Depends on Court>",
  "summary": "<2-3 sentence plain-English summary of the FIR's legal standing>"
}}"""

        resp = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1, max_tokens=1500,
        )
        raw = resp.choices[0].message.content.strip()
        m = _re.search(r'\{.*\}', raw, _re.DOTALL)
        result = json.loads(m.group()) if m else {"summary": raw, "sections_applied": []}
        return jsonify(result)
    except json.JSONDecodeError:
        return jsonify({"error": "Could not parse FIR analysis — try again."}), 500
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/predict-outcome", methods=["POST"])
@login_required
def predict_outcome():
    """Predict likely case outcome based on offense and context."""
    if not groq_client:
        return jsonify({"error": "Groq not configured"}), 500
    try:
        import re as _re
        d           = request.get_json(force=True)
        offense     = d.get("offense", "").strip()
        court_level = d.get("court_level", "Sessions Court")
        state       = d.get("state", "India (General)")
        details     = d.get("details", "").strip()
        if not offense:
            return jsonify({"error": "Please describe the offense"}), 400

        today = datetime.datetime.now().strftime("%d %B %Y")
        prompt = f"""You are an experienced Indian criminal lawyer with 25 years of practice.
Based on Indian case law and statistics, predict the likely outcome.

Offense: {offense}
Court Level: {court_level}
State: {state}
Additional facts: {details or 'None provided'}
Today: {today}

Return ONLY valid JSON (no markdown, no extra text):
{{
  "bail_probability": <integer 0-100>,
  "conviction_probability": <integer 0-100>,
  "sentence_range": "<e.g. 3–7 years / Fine only / Life imprisonment>",
  "typical_timeline": "<e.g. 2–4 years for trial>",
  "key_factors_for_accused": ["<factor that helps accused>"],
  "key_factors_against_accused": ["<factor that hurts accused>"],
  "similar_cases_basis": "<brief note on what case patterns this prediction is based on>",
  "recommended_strategy": "<1–2 sentence legal strategy>",
  "confidence": <integer 0-100>,
  "disclaimer": "This is an AI prediction based on general patterns and is not legal advice. Consult a qualified lawyer."
}}"""

        resp = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2, max_tokens=900,
        )
        raw = resp.choices[0].message.content.strip()
        m = _re.search(r'\{.*\}', raw, _re.DOTALL)
        result = json.loads(m.group()) if m else {"recommended_strategy": raw}
        return jsonify(result)
    except json.JSONDecodeError:
        return jsonify({"error": "Could not parse prediction — try again."}), 500
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/case-status", methods=["POST"])
@login_required
def case_status():
    """Lookup live court case status by CNR number via eCourts API."""
    try:
        d   = request.get_json(force=True)
        cnr = d.get("cnr", "").strip()
        if not cnr:
            return jsonify({"error": "Please provide a CNR number"}), 400
        result = get_case_status_by_cnr(cnr)
        if result is None:
            return jsonify({"error": "No result returned"}), 500
        return jsonify(result)
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/indian-kanoon", methods=["POST"])
@login_required
def indian_kanoon_search_api():
    """Direct Indian Kanoon case search."""
    try:
        d     = request.get_json(force=True)
        query = d.get("query", "").strip()
        k     = min(int(d.get("k", 5)), 10)
        if not query:
            return jsonify({"error": "Please provide a search query"}), 400
        results = search_indiankanoon(query, k=k)
        return jsonify({"results": results, "count": len(results),
                        "configured": bool(os.getenv("INDIANKANOON_API_TOKEN"))})
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500



@app.route("/api/legal-timeline", methods=["POST"])
@login_required
def legal_timeline():
    """Track the historical evolution of a law or legal topic in India."""
    try:
        d     = request.get_json(force=True)
        topic = d.get("topic", "").strip()
        if not topic:
            return jsonify({"error": "Please provide a law or topic name"}), 400

        prompt = f"""You are an expert Indian legal historian. Trace the complete evolution and timeline of:

"{topic}"

Respond ONLY as valid JSON in this exact structure:
{{
  "title": "<official full name of the law/topic>",
  "summary": "<2-sentence overview of what this law covers>",
  "timeline": [
    {{
      "year": "<year or year range>",
      "event": "<title of milestone>",
      "detail": "<1-2 sentences explaining the significance>",
      "type": "<one of: enactment | amendment | landmark_case | repeal | notification | constitutional>"
    }}
  ],
  "current_status": "<current state of the law as of 2025>",
  "key_sections": ["<section1>", "<section2>", "<section3>"],
  "landmark_cases": [
    {{"name": "<case name year>", "significance": "<one sentence>"}}
  ],
  "future_outlook": "<any pending amendments, reforms, or Bills>"
}}

Include at least 8 timeline entries spanning from origin to 2025. Be accurate and factual."""

        resp = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1, max_tokens=1800,
        )
        raw = resp.choices[0].message.content.strip()
        import re as _re2
        m = _re2.search(r'\{.*\}', raw, _re2.DOTALL)
        result = json.loads(m.group()) if m else {"title": topic, "summary": raw, "timeline": []}
        return jsonify(result)
    except json.JSONDecodeError:
        return jsonify({"error": "Could not parse timeline — try again."}), 500
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ══════════════════════════════════════════════════════════════════════════════
# NOVEL FEATURES
# ══════════════════════════════════════════════════════════════════════════════

_DISTRESS_KEYWORDS = {
    "suicide","kill myself","end my life","want to die","no reason to live",
    "domestic violence","being beaten","he hits me","she hits me",
    "help me escape","afraid for my life","threatened to kill",
    "being abused","sexual assault","raped","harassed daily",
}
_HELPLINES = [
    ("Police","100"),("Women Helpline","1091"),("NCW Helpline","7827170170"),
    ("iCall Mental Health","9152987821"),("Childline","1098"),("Legal Aid NALSA","15100"),
]

def detect_distress(text: str) -> dict | None:
    if any(k in text.lower() for k in _DISTRESS_KEYWORDS):
        return {"detected": True, "helplines": _HELPLINES,
                "message": "⚠️ It sounds like you may be in a difficult or dangerous situation. Help is available:"}
    return None


@app.route("/api/citation-network", methods=["POST"])
@login_required
def citation_network():
    if not groq_client: return jsonify({"error": "Groq not configured"}), 500
    try:
        import re as _re
        d = request.get_json(force=True)
        topic = d.get("topic","").strip()
        if not topic: return jsonify({"error": "Please enter a legal topic or case name"}), 400
        prompt = f"""You are an expert on Indian Supreme Court jurisprudence.
Build a citation network for: "{topic}"
Return ONLY valid JSON (no markdown):
{{"root":{{"id":"root","label":"<main case>","year":"<year>","court":"<court>","significance":"<1-sentence>"}},"nodes":[{{"id":"n1","label":"<case>","year":"<year>","court":"<court>","type":"cited_by"}},{{"id":"n2","label":"<case>","year":"<year>","court":"<court>","type":"followed"}}],"edges":[{{"from":"root","to":"n1","relation":"cited in"}},{{"from":"n1","to":"n2","relation":"followed by"}}],"summary":"<2-sentence evolution summary>"}}
Include 5-8 real well-known Indian cases only."""
        resp = groq_client.chat.completions.create(model="llama-3.3-70b-versatile",
            messages=[{"role":"user","content":prompt}], temperature=0.1, max_tokens=1200)
        raw = resp.choices[0].message.content.strip()
        m = _re.search(r'\{.*\}', raw, _re.DOTALL)
        return jsonify(json.loads(m.group()) if m else {"error":"Parse error","raw":raw})
    except Exception as e:
        traceback.print_exc(); return jsonify({"error": str(e)}), 500


@app.route("/api/compliance-calendar", methods=["POST"])
@login_required
def compliance_calendar():
    if not groq_client: return jsonify({"error": "Groq not configured"}), 500
    try:
        import re as _re
        d = request.get_json(force=True)
        business_type = d.get("business_type","").strip()
        state = d.get("state","India").strip()
        today = datetime.datetime.now().strftime("%d %B %Y")
        if not business_type: return jsonify({"error": "Please enter your business type"}), 400
        prompt = f"""Indian business compliance expert. Generate compliance calendar for: {business_type} in {state}. Today: {today}
Return ONLY valid JSON:
{{"business":"{business_type}","state":"{state}","events":[{{"title":"<task>","due_date":"<DD Mon YYYY or Monthly>","frequency":"<monthly|quarterly|annual>","law":"<Act name>","penalty":"<penalty>","priority":"<high|medium|low>","days_remaining":null}}],"critical_count":<int>,"tip":"<most important tip>"}}
Include 8-12 real compliances (GST, labour, licences, ROC, etc.)."""
        resp = groq_client.chat.completions.create(model="llama-3.3-70b-versatile",
            messages=[{"role":"user","content":prompt}], temperature=0.1, max_tokens=1400)
        raw = resp.choices[0].message.content.strip()
        m = _re.search(r'\{.*\}', raw, _re.DOTALL)
        return jsonify(json.loads(m.group()) if m else {"error":"Parse error","raw":raw})
    except Exception as e:
        traceback.print_exc(); return jsonify({"error": str(e)}), 500


@app.route("/api/cost-estimate", methods=["POST"])
@login_required
def cost_estimate():
    if not groq_client: return jsonify({"error": "Groq not configured"}), 500
    try:
        import re as _re
        d = request.get_json(force=True)
        case_type   = d.get("case_type","").strip()
        court_level = d.get("court_level","District Court").strip()
        city        = d.get("city","India").strip()
        claim_value = d.get("claim_value","").strip()
        if not case_type: return jsonify({"error": "Please describe the case type"}), 400
        prompt = f"""Indian legal cost expert. Estimate full legal cost:
Case: {case_type}, Court: {court_level}, City: {city}, Claim: {claim_value or 'not specified'}
Return ONLY valid JSON:
{{"case_type":"{case_type}","court":"{court_level}","breakdown":[{{"item":"Court filing fee","min":<int>,"max":<int>,"note":"<note>"}},{{"item":"Advocate retainer","min":<int>,"max":<int>,"note":"<note>"}},{{"item":"Per-hearing fee","min":<int>,"max":<int>,"note":"<note>"}},{{"item":"Stamp duty","min":<int>,"max":<int>,"note":"<note>"}},{{"item":"Miscellaneous","min":<int>,"max":<int>,"note":"process server etc."}}],"total_min":<int>,"total_max":<int>,"typical_duration":"<e.g. 2-4 years>","worth_it_analysis":"<1-2 sentences>","money_saving_tips":["<tip1>","<tip2>"],"free_options":"<NALSA, consumer forum etc.>"}}
All amounts in INR. Be realistic for Indian courts."""
        resp = groq_client.chat.completions.create(model="llama-3.3-70b-versatile",
            messages=[{"role":"user","content":prompt}], temperature=0.1, max_tokens=1000)
        raw = resp.choices[0].message.content.strip()
        m = _re.search(r'\{.*\}', raw, _re.DOTALL)
        return jsonify(json.loads(m.group()) if m else {"error":"Parse error","raw":raw})
    except Exception as e:
        traceback.print_exc(); return jsonify({"error": str(e)}), 500


@app.route("/api/two-sided", methods=["POST"])
@login_required
def two_sided():
    if not groq_client: return jsonify({"error": "Groq not configured"}), 500
    try:
        import re as _re
        d = request.get_json(force=True)
        dispute = d.get("dispute","").strip()
        role    = d.get("role","").strip()
        if not dispute: return jsonify({"error": "Please describe the dispute"}), 400
        prompt = f"""Expert Indian trial lawyer. Analyze both sides:
Dispute: {dispute}
User role: {role or 'Not specified'}
Return ONLY valid JSON:
{{"plaintiff":{{"strongest_arguments":["<a1>","<a2>","<a3>"],"key_sections":["<s1>"],"landmark_cases":["<c1>"],"weaknesses":["<w1>"],"winning_probability":<int>,"strategy":"<1-sentence>"}},"defendant":{{"strongest_arguments":["<a1>","<a2>","<a3>"],"key_sections":["<s1>"],"landmark_cases":["<c1>"],"weaknesses":["<w1>"],"winning_probability":<int>,"strategy":"<1-sentence>"}},"neutral_assessment":"<2-sentence balanced view>","recommended_resolution":"<best alternative to litigation>"}}"""
        resp = groq_client.chat.completions.create(model="llama-3.3-70b-versatile",
            messages=[{"role":"user","content":prompt}], temperature=0.2, max_tokens=1200)
        raw = resp.choices[0].message.content.strip()
        m = _re.search(r'\{.*\}', raw, _re.DOTALL)
        return jsonify(json.loads(m.group()) if m else {"error":"Parse error","raw":raw})
    except Exception as e:
        traceback.print_exc(); return jsonify({"error": str(e)}), 500


@app.route("/api/summarize-judgment", methods=["POST"])
@login_required
def summarize_judgment():
    if not groq_client: return jsonify({"error": "Groq not configured"}), 500
    try:
        import re as _re
        d    = request.get_json(force=True)
        text = d.get("text","").strip()
        if not text: return jsonify({"error": "Please provide the judgment text"}), 400
        prompt = f"""Senior Indian lawyer. Summarize this court judgment:

{text[:6000]}

Return ONLY valid JSON:
{{"case_name":"<name>","citation":"<citation>","court":"<court>","date":"<date>","bench":"<judges>","key_facts":["<f1>","<f2>","<f3>"],"legal_issues":["<i1>","<i2>"],"ratio_decidendi":"<core legal principle — 2-3 sentences>","ruling":"<what court decided — 1-2 sentences>","sections_applied":["<s1>"],"impact":"<significance for future cases>","dissent":null,"plain_english":"<explain in simple language — 2-3 sentences>"}}"""
        resp = groq_client.chat.completions.create(model="llama-3.3-70b-versatile",
            messages=[{"role":"user","content":prompt}], temperature=0.1, max_tokens=1200)
        raw = resp.choices[0].message.content.strip()
        m = _re.search(r'\{.*\}', raw, _re.DOTALL)
        return jsonify(json.loads(m.group()) if m else {"error":"Parse error","raw":raw})
    except Exception as e:
        traceback.print_exc(); return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    print("\n" + "="*55)
    print("  ⚖️  LawPilot AI v3 — Indian Legal Chatbot")
    print("="*55)
    print(f"  Groq API Key  : {'✅ Set' if GROQ_API_KEY else '❌ NOT SET'}")
    try:
        from db import get_conn
        with get_conn() as _c: _c.execute("SELECT 1")
        print("  Legal Index   : ✅ Found")
        print("  Case Index    : ✅ Found")
    except Exception:
        print("  Database      : ⚠️  Not connected — check DATABASE_URL in .env")
    print("  Open: http://localhost:5000\n")
    app.run(debug=True, host="0.0.0.0", port=5000)

