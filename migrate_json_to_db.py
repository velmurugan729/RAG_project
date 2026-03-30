"""
migrate_json_to_db.py
One-time script: imports users.json + chat_sessions/*.json into PostgreSQL.
Run ONCE after the new tables are created:
    python migrate_json_to_db.py
JSON files are NOT deleted (kept as backup).
"""

import json, os, sys
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

from db import get_conn
import psycopg2.extras

USERS_FILE   = Path("users.json")
SESSIONS_DIR = Path("chat_sessions")


def migrate_users():
    if not USERS_FILE.exists():
        print("users.json not found — skipping user migration.")
        return 0

    with open(USERS_FILE, encoding="utf-8") as f:
        users = json.load(f)

    migrated = 0
    skipped  = 0
    with get_conn() as conn:
        with conn.cursor() as cur:
            for username, info in users.items():
                try:
                    cur.execute(
                        """INSERT INTO users (username, password_hash, created_at)
                           VALUES (%s, %s, %s)
                           ON CONFLICT (username) DO NOTHING""",
                        (username, info["password_hash"], info.get("created_at"))
                    )
                    if cur.rowcount:
                        migrated += 1
                    else:
                        skipped += 1
                except Exception as e:
                    print(f"  ⚠ Skipping user '{username}': {e}")
    print(f"  Users: {migrated} migrated, {skipped} already existed.")
    return migrated


def migrate_sessions():
    if not SESSIONS_DIR.exists():
        print("chat_sessions/ not found — skipping session migration.")
        return 0, 0

    files = list(SESSIONS_DIR.glob("*.json"))
    sess_count = 0
    msg_count  = 0
    skipped    = 0

    with get_conn() as conn:
        with conn.cursor() as cur:
            for path in sorted(files):
                try:
                    with open(path, encoding="utf-8") as f:
                        data = json.load(f)

                    sid      = data.get("session_id") or path.stem
                    username = data.get("user", "")
                    title    = data.get("title") or "Imported Chat"
                    created  = data.get("created_at")
                    messages = data.get("messages", [])

                    # Ensure user exists (create a placeholder if not)
                    cur.execute("SELECT 1 FROM users WHERE username = %s", (username,))
                    if not cur.fetchone():
                        print(f"  ⚠ User '{username}' not found in DB — creating placeholder for session {sid}")
                        cur.execute(
                            "INSERT INTO users (username, password_hash) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                            (username, "MIGRATED_NO_PASSWORD")
                        )

                    # Insert session
                    cur.execute(
                        """INSERT INTO chat_sessions (session_id, username, title, created_at, updated_at)
                           VALUES (%s, %s, %s, %s, %s)
                           ON CONFLICT (session_id) DO NOTHING""",
                        (sid, username, title, created, created)
                    )
                    if cur.rowcount == 0:
                        skipped += 1
                        continue  # already migrated

                    # Insert messages
                    for msg in messages:
                        cur.execute(
                            """INSERT INTO chat_messages (session_id, role, content, metadata, created_at)
                               VALUES (%s, %s, %s, %s, %s)""",
                            (
                                sid,
                                msg.get("role", "user"),
                                msg.get("content", ""),
                                json.dumps(msg.get("metadata", {})),
                                msg.get("timestamp"),
                            )
                        )
                        msg_count += 1

                    sess_count += 1

                except Exception as e:
                    print(f"  ⚠ Failed to migrate {path.name}: {e}")

    print(f"  Sessions: {sess_count} migrated, {skipped} already existed.")
    print(f"  Messages: {msg_count} migrated.")
    return sess_count, msg_count


def verify():
    """Print row counts from the DB for quick sanity check."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            for table in ("users", "chat_sessions", "chat_messages"):
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                count = cur.fetchone()[0]
                print(f"  {table}: {count} rows")


if __name__ == "__main__":
    print("\n=== LawPilot AI: JSON → PostgreSQL Migration ===\n")

    # First create the tables if they don't exist
    print("[0] Ensuring tables exist...")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    username      TEXT PRIMARY KEY,
                    password_hash TEXT NOT NULL,
                    created_at    TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS chat_sessions (
                    session_id TEXT PRIMARY KEY,
                    username   TEXT NOT NULL,
                    title      TEXT,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id         SERIAL PRIMARY KEY,
                    session_id TEXT        NOT NULL,
                    role       TEXT        NOT NULL,
                    content    TEXT        NOT NULL,
                    metadata   JSONB       DEFAULT '{}',
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
    print("  Tables ready.\n")

    print("[1] Migrating users...")
    migrate_users()

    print("\n[2] Migrating chat sessions...")
    migrate_sessions()

    print("\n[3] Verification — current DB row counts:")
    verify()

    print("\n✅ Migration complete! JSON files kept as backup in chat_sessions/ and users.json\n")

