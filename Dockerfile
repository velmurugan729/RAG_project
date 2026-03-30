# ── LawPilot AI Flask App ──────────────────────────────────────────────────────────
FROM python:3.11-slim

# System deps for psycopg2, pdfplumber, Pillow
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev poppler-utils tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps first (layer caching)
COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install --no-cache-dir --retries 5 --timeout 60 -r requirements.txt && \
    pip install --no-cache-dir requests

# Pre-download the embedding model so it's baked into the image
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"

# Copy application source
COPY . .

# Flask listens on 5000
EXPOSE 5000

CMD ["python", "app.py"]

