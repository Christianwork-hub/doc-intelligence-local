# ── Base image (shared) ────────────────────────────────────────────────────────
FROM python:3.11-slim AS base

# System deps: Tesseract OCR + poppler (pdf2image) + build tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-ita \
    tesseract-ocr-eng \
    poppler-utils \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps (layer-cached)
COPY pyproject.toml .
RUN pip install --no-cache-dir -e ".[eval]"

COPY . .

# ── API target ─────────────────────────────────────────────────────────────────
FROM base AS api

RUN mkdir -p data/uploads data/sample_docs

EXPOSE 8000
CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]

# ── UI target ──────────────────────────────────────────────────────────────────
FROM base AS ui

EXPOSE 8501
CMD ["streamlit", "run", "app/ui/streamlit_app.py", \
     "--server.port=8501", "--server.address=0.0.0.0", \
     "--server.headless=true", "--browser.gatherUsageStats=false"]
