# ─────────────────────────────────────────────────────────────────────────────
# Dockerfile optimizado para FlightRadar AI
# Multi-stage build: imagen final ligera (~200MB vs ~1.2GB sin optimizar)
# Compatible con: Docker, Hugging Face Spaces, Railway, Fly.io, Render
# ─────────────────────────────────────────────────────────────────────────────

# ── Stage 1: Builder ──────────────────────────────────────────────────────────
FROM python:3.11-slim AS builder

# Evitar archivos .pyc y usar stdout sin buffer
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

# Instalar dependencias de compilación (solo en builder stage)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# Copiar requirements y crear virtualenv
COPY requirements.txt .
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
RUN pip install --upgrade pip && pip install -r requirements.txt


# ── Stage 2: Runtime ──────────────────────────────────────────────────────────
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    # Streamlit config via env vars
    STREAMLIT_SERVER_PORT=7860 \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false \
    STREAMLIT_THEME_BASE=dark

# Copiar solo el virtualenv del builder (sin herramientas de compilación)
COPY --from=builder /opt/venv /opt/venv

# Crear usuario no-root (buena práctica de seguridad)
RUN useradd -m -u 1000 appuser
USER appuser
WORKDIR /app

# Copiar código de la aplicación
COPY --chown=appuser:appuser . .

# Puerto expuesto (HF Spaces usa 7860, Docker local puede usar 8501)
EXPOSE 7860

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:7860/_stcore/health')"

# Comando de inicio
CMD ["streamlit", "run", "app.py", \
     "--server.port=7860", \
     "--server.address=0.0.0.0", \
     "--server.headless=true"]
