"""
module1_ingest.py
-----------------
Reads PDFs from /data, chunks text, embeds with sentence-transformers,
and stores vectors in PostgreSQL pgvector (legal_chunks table).
"""

import os
import pdfplumber
from langdetect import detect
from sentence_transformers import SentenceTransformer
import numpy as np
from pgvector.psycopg2 import register_vector
from db import get_conn
from dotenv import load_dotenv
load_dotenv()

DATA_DIR   = "data"
CHUNK_SIZE = 500


def extract_text_from_pdf(file_path: str) -> str:
    text = ""
    try:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                t = page.extract_text()
                if t:
                    text += t + "\n"
    except Exception:
        pass

    # Fall back to OCR if pdfplumber found nothing
    if len(text.strip()) < 50:
        try:
            import pytesseract
            from pdf2image import convert_from_path
            POPPLER = os.getenv("POPPLER_PATH", r"C:\poppler\Library\bin")
            print("Using OCR for:", os.path.basename(file_path))
            for img in convert_from_path(file_path, poppler_path=POPPLER):
                text += pytesseract.image_to_string(img)
        except Exception as e:
            print(f"  OCR failed: {e}")
    return text


def chunk_text(text: str, size: int = CHUNK_SIZE) -> list[str]:
    return [
        text[i:i + size].strip()
        for i in range(0, len(text), size)
        if len(text[i:i + size].strip()) > 50
    ]


def main():
    all_chunks: list[str] = []
    for filename in os.listdir(DATA_DIR):
        if not filename.endswith(".pdf"):
            continue
        path = os.path.join(DATA_DIR, filename)
        print(f"\nReading: {filename}")
        text = extract_text_from_pdf(path)
        if not text.strip():
            print(f"  ⚠️  No text extracted from {filename}")
            continue
        try:
            lang = detect(text[:200])
        except Exception:
            lang = "unknown"
        print(f"  Language: {lang}")
        chunks = chunk_text(text)
        print(f"  Chunks: {len(chunks)}")
        all_chunks.extend(chunks)

    if not all_chunks:
        print("\n❌ No text extracted. Check your PDFs.")
        return

    print(f"\nTotal chunks: {len(all_chunks)}")
    print("Loading embedding model…")
    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    embeddings = model.encode(all_chunks, show_progress_bar=True)
    print(f"Embedding shape: {embeddings.shape}")

    print("Inserting into pgvector legal_chunks table…")
    with get_conn() as conn:
        register_vector(conn)
        # Clear existing chunks so re-running is idempotent
        with conn.cursor() as cur:
            cur.execute("TRUNCATE TABLE legal_chunks RESTART IDENTITY")
        rows = [(all_chunks[i], embeddings[i].astype(np.float32))
                for i in range(len(all_chunks))]
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO legal_chunks (text, embedding) VALUES (%s, %s)",
                rows
            )

    print(f"\n✅ Stored {len(all_chunks)} chunks in pgvector (legal_chunks table)")


if __name__ == "__main__":
    main()
