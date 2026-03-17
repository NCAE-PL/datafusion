# Dockerfile for DataFusion Core Application
# Lightweight container without Airflow dependencies

ARG PYTHON_IMAGE=python:3.12-slim-bookworm

# ===========================================
# Stage 1: Builder - Install dependencies and project
# ===========================================
FROM ${PYTHON_IMAGE} AS builder

# Install uv
RUN pip install --no-cache-dir uv

# UV specific environment variables
ENV DEBIAN_FRONTEND=noninteractive \
    UV_NO_DEV=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never \
    UV_CACHE_DIR=/root/.cache/uv

WORKDIR /app

# Layer 1: Install dependencies only (cached)
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=${UV_CACHE_DIR} \
    uv sync --locked --no-install-project --no-editable

# Layer 2: Copy project and sync
COPY datafusion/ ./datafusion/
RUN --mount=type=cache,target=${UV_CACHE_DIR} \
    uv sync --locked --no-editable

# ===========================================
# Stage 2: Core Runtime (CLI only)
# ===========================================
FROM ${PYTHON_IMAGE} AS core

# Environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PROJECT_DIR=/app

WORKDIR ${PROJECT_DIR}

# Install runtime dependencies (CLI only - no GUI)
RUN --mount=type=cache,target=/var/cache/apt/archives \
    --mount=type=cache,target=/var/lib/apt/lists \
    apt-get update && apt-get install -y --no-install-recommends \
    gdal-bin \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN useradd -m -u 1321 appuser

# Copy virtual environment from builder (no source code)
COPY --from=builder --chown=appuser:appuser /app/.venv /app/.venv

# Activate virtual environment via PATH
ENV PATH="/app/.venv/bin:$PATH"

# Copy additional files needed for runtime
COPY --chown=appuser:appuser alembic.ini ${PROJECT_DIR}/
COPY --chown=appuser:appuser logging.yml ${PROJECT_DIR}/
COPY --chown=appuser:appuser datafusion/alembic/ ${PROJECT_DIR}/datafusion/alembic/
COPY --chown=appuser:appuser datafusion/sql_queries/ ${PROJECT_DIR}/datafusion/sql_queries/
COPY --chown=appuser:appuser scripts/ ${PROJECT_DIR}/scripts/

RUN chmod +x ${PROJECT_DIR}/scripts/db-migrate.sh && \
    chown -R appuser:appuser ${PROJECT_DIR}

USER appuser

# Default command - show help
CMD ["all_runner", "--help"]

# ===========================================
# Stage 3: GUI Runtime (optional)
# ===========================================
FROM core AS gui

# Switch to root for package installation
USER root

# Install GUI dependencies on top of core
RUN --mount=type=cache,target=/var/cache/apt/archives \
    --mount=type=cache,target=/var/lib/apt/lists \
    apt-get update && apt-get install -y --no-install-recommends \
    # X11 client libraries
    libx11-6 \
    libxext6 \
    libxrender1 \
    libxrandr2 \
    libxfixes3 \
    libxi6 \
    libxtst6 \
    # Qt platform/xcb plugin dependencies
    libxcb1 \
    libxcb-cursor0 \
    libxcb-icccm4 \
    libxcb-image0 \
    libxcb-keysyms1 \
    libxcb-randr0 \
    libxcb-render-util0 \
    libxcb-shape0 \
    libxcb-xinerama0 \
    libxcb-xkb1 \
    libxkbcommon0 \
    libxkbcommon-x11-0 \
    # OpenGL (required by Qt)
    libgl1-mesa-glx \
    libglib2.0-0 \
    libegl1 \
    libdbus-1-3 \
    # Font rendering
    libfontconfig1 \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# Use xcb platform plugin (X11-compatible, works over forwarding)
ENV QT_QPA_PLATFORM=xcb
# Disable Qt's crash handler (not needed in container)
ENV QT_LOGGING_RULES="*.debug=false"

# Override CMD to show GUI hint
CMD ["start", "--help"]
