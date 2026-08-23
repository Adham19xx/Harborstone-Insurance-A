# Multi-stage reproducible Dockerfile for Harborstone Insurance Platform
FROM python:3.11-slim AS base

# Prevent Python from writing .pyc files & enable unbuffered stdout
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PORT=8000
ENV API_MODE=real

WORKDIR /app

# Install system dependencies (build-essential, curl for healthcheck)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy and install dependencies
COPY requirements.txt.txt .
COPY agent/requirements.txt agent_requirements.txt
COPY planning/requirements.txt planning_requirements.txt

RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt.txt && \
    pip install --no-cache-dir -r agent_requirements.txt && \
    pip install --no-cache-dir -r planning_requirements.txt && \
    pip install --no-cache-dir fastmcp chromadb rank_bm25 tabulate pytest pytest-asyncio networkx uvicorn starlette httpx

# Copy full application codebase and static assets
COPY . .

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/api/health || exit 1

# Start the REST API & Web Platform
CMD ["python", "server_api.py"]
