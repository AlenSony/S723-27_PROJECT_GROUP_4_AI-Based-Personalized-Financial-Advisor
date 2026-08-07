# Dockerfile for the FastAPI backend service
FROM python:3.10-slim
WORKDIR /app

# System dependencies for bank statement parser:
# - tesseract-ocr: OCR for scanned PDF pages
# - poppler-utils: PDF rendering for pdf2image
# - ghostscript: Required by camelot-py for PDF table extraction
# - libgl1: Required by opencv-python
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    poppler-utils \
    ghostscript \
    libgl1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
