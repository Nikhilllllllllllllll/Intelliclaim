# =============================================================
# IntelliClaim Backend - Production Container Image
# =============================================================
FROM python:3.11-slim as base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

WORKDIR /app

# Install system dependencies for OpenCV headless and networking
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python requirements
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

# Copy backend application source and test fixtures
COPY backend /app/backend
COPY tests /app/tests

# Create non-root system user and configure permissions
RUN groupadd -g 10001 intelliclaim && \
    useradd -m -u 10001 -g intelliclaim intelliclaim && \
    mkdir -p /app/data/claim_docs/bills /app/data/claim_docs/replies && \
    chown -R intelliclaim:intelliclaim /app

# Switch to non-root user for hardened container execution
USER intelliclaim

# Expose FastAPI listening port
EXPOSE 8000

# Container healthcheck probe
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Production application entrypoint
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
