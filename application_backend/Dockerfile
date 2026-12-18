FROM python:3.13-slim-bookworm

# WeasyPrint's runtime libraries (PDF generation via Pango/Cairo) -- no -dev packages needed,
# the Python side (pycairo/cairocffi/etc.) installs as prebuilt wheels below.
RUN apt-get update && apt-get install -y --no-install-recommends \
        libpango-1.0-0 libpangoft2-1.0-0 libpangocairo-1.0-0 \
        libcairo2 libgdk-pixbuf-2.0-0 fonts-dejavu-core shared-mime-info \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY . .
ENV PATH="/app/.venv/bin:$PATH"

# Render only runs one service for this demo: the job-queue worker in the background, the API
# in the foreground (the thing Render's health check and $PORT binding apply to).
CMD ["sh", "-c", "PYTHONPATH=/app python worker/main.py & exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
