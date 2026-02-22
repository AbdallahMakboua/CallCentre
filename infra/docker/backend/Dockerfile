# ============================================================
# Stage 1: Development
# ============================================================
FROM python:3.12-slim AS dev

WORKDIR /app

# Install system deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy only dependency file first (layer caching)
COPY backend/pyproject.toml ./pyproject.toml

# Install Python dependencies (dev extras)
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir \
    fastapi \
    "uvicorn[standard]" \
    sqlalchemy \
    asyncpg \
    alembic \
    "pydantic>=2.6.0" \
    "pydantic-settings>=2.2.0" \
    "python-jose[cryptography]" \
    "passlib[argon2]" \
    "argon2-cffi>=23.1.0" \
    "celery[redis]" \
    redis \
    httpx \
    python-multipart \
    jinja2 \
    markdown \
    python-slugify \
    email-validator \
    structlog \
    prometheus-client \
    "sentry-sdk[fastapi]" \
    boto3 \
    stripe \
    flower

# Copy backend source
COPY backend/ .

# Set entrypoint as executable BEFORE creating user
RUN chmod +x /app/entrypoint.sh

# Create non-root user and change ownership
RUN adduser --disabled-password --gecos "" appuser && \
    chown -R appuser:appuser /app

USER appuser

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# ============================================================
# Stage 2: Production
# ============================================================
FROM python:3.12-slim AS prod

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY backend/pyproject.toml ./pyproject.toml

RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir \
    fastapi \
    "uvicorn[standard]" \
    gunicorn \
    sqlalchemy \
    asyncpg \
    alembic \
    "pydantic>=2.6.0" \
    "pydantic-settings>=2.2.0" \
    "python-jose[cryptography]" \
    "passlib[argon2]" \
    "argon2-cffi>=23.1.0" \
    "celery[redis]" \
    redis \
    httpx \
    python-multipart \
    jinja2 \
    markdown \
    python-slugify \
    email-validator \
    structlog \
    prometheus-client \
    "sentry-sdk[fastapi]" \
    boto3 \
    stripe

COPY backend/ .

# Set entrypoint as executable BEFORE creating user
RUN chmod +x /app/entrypoint.sh

# Create non-root user and change ownership
RUN adduser --disabled-password --gecos "" appuser && \
    chown -R appuser:appuser /app

USER appuser

HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["gunicorn", "app.main:app", \
    "--worker-class", "uvicorn.workers.UvicornWorker", \
    "--workers", "4", \
    "--bind", "0.0.0.0:8000", \
    "--timeout", "120"]
