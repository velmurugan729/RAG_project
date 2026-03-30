"""
module5_cases_ingest.py
-----------------------
Embeds Indian court judgment summaries and stores them in the
PostgreSQL pgvector `cases` table.

Run once (or whenever judgments.json is updated):
    python module5_cases_ingest.py
"""

import json
import os
import numpy as np
from sentence_transformers import SentenceTransformer
from pgvector.psycopg2 import register_vector
from db import get_conn
from dotenv import load_dotenv
load_dotenv()

JUDGMENTS_PATH = os.path.join("data", "cases", "judgments.json")


def main():
    if not os.path.exists(JUDGMENTS_PATH):
        print(f"❌  Dataset not found at: {JUDGMENTS_PATH}")
        return

    with open(JUDGMENTS_PATH, "r", encoding="utf-8") as f:
        judgments = json.load(f)

    print(f"✅  Loaded {len(judgments)} judgments")

    summaries = [j.get("summary", "") for j in judgments]

    print("Loading embedding model…")
    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

    print("Embedding case summaries…")
    embeddings = model.encode(summaries, show_progress_bar=True)
    print(f"Embedding shape: {embeddings.shape}")

    print("Inserting into pgvector cases table…")
    with get_conn() as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            cur.execute("TRUNCATE TABLE cases RESTART IDENTITY")

        rows = [
            (
                j.get("case_name", ""),
                j.get("year", ""),
                j.get("court", ""),
                j.get("section", ""),
                j.get("legal_principle", ""),
                j.get("decision", ""),
                j.get("url", ""),
                j.get("citation", ""),
                embeddings[i].astype(np.float32),
            )
            for i, j in enumerate(judgments)
        ]
        with conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO cases
                   (case_name, year, court, section, legal_principle, decision, url, citation, embedding)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                rows
            )

    print(f"\n✅  Stored {len(judgments)} cases in pgvector (cases table)")
    print("🎉  Case ingestion complete!")


if __name__ == "__main__":
    main()
