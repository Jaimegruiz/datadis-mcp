# ─────────────────────────────────────────────────────────────────────────────
# Stage 1: Builder
#   Installs all Python dependencies into an isolated virtual environment.
#   This stage is discarded in the final image — only the venv is copied.
# ─────────────────────────────────────────────────────────────────────────────
FROM python:3.12-slim AS builder

WORKDIR /build

# Install build-time system dependencies only
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc \
    && rm -rf /var/lib/apt/lists/*

# Create isolated virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy requirements first — Docker layer cache: only invalidated when deps change
COPY requirements.txt .

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt


# ─────────────────────────────────────────────────────────────────────────────
# Stage 2: Runtime
#   Minimal image with only what's needed to run the server.
#   No compiler, no pip, no build tools.
# ─────────────────────────────────────────────────────────────────────────────
FROM python:3.12-slim AS runtime

# Security: create a dedicated non-root user
RUN groupadd --gid 1000 appgroup \
    && useradd \
        --uid 1000 \
        --gid 1000 \
        --no-create-home \
        --shell /bin/false \
        appuser

WORKDIR /app

# Copy the virtual environment from the builder stage
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy application source code with correct ownership
COPY --chown=appuser:appgroup . .

# Drop privileges
USER appuser

# MCP over SSE/HTTP uses port 8000 by default
EXPOSE 8000

# Health check: verify TCP port is accepting connections
# Uses Python socket to avoid installing curl/wget in the image
HEALTHCHECK \
    --interval=30s \
    --timeout=10s \
    --start-period=15s \
    --retries=3 \
    CMD python -c "\
import socket, sys; \
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM); \
s.settimeout(5); \
code = s.connect_ex(('127.0.0.1', 8000)); \
s.close(); \
sys.exit(0 if code == 0 else 1)"

# Default: run with SSE transport (HTTP-based, suitable for containers)
# Override MCP_TRANSPORT=stdio for local Claude Desktop / Cursor usage
ENTRYPOINT ["python", "server.py"]
