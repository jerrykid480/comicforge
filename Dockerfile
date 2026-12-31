# syntax=docker/dockerfile:1.7

# Build the React application. Keep dependency installation separate from
# application source so source changes do not invalidate the npm layer.
FROM node:26-alpine AS frontend-build
WORKDIR /frontend

# Use the same committed dependency graph and install strategy as CI.
COPY frontend/package.json frontend/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm,sharing=locked \
    npm ci --no-audit --no-fund

COPY frontend/ ./
RUN npm run build

# Run the API and serve the compiled frontend from one container.
FROM python:3.15-slim-trixie AS runtime
ARG APP_BUILD_VERSION=1.1.0-dev
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    APP_BUILD_VERSION=${APP_BUILD_VERSION} \
    PUID=99 \
    PGID=100 \
    UMASK=002 \
    UV_CACHE_DIR=/root/.cache/uv

WORKDIR /app

# rarfile continues to use 7-Zip for inspection and compatibility fallback.
# bsdtar (libarchive-tools) provides the one-pass CBR conversion fast path.
# gosu drops privileges to the configured runtime UID and GID.
RUN set -eux; \
    if [ -f /etc/apt/sources.list.d/debian.sources ]; then \
        sed -i 's/^Components: main$/Components: main contrib non-free non-free-firmware/' /etc/apt/sources.list.d/debian.sources; \
    else \
        sed -i 's/ main$/ main contrib non-free non-free-firmware/' /etc/apt/sources.list; \
    fi; \
    apt-get update; \
    apt-get install -y --no-install-recommends 7zip 7zip-rar libarchive-tools gosu; \
    7z i | grep -q 'Rar'; \
    bsdtar --version; \
    rm -rf /var/lib/apt/lists/*

# Resolve and install the production dependency set from pyproject.toml.
# The temporary lock generation is replaced by the committed lock in the
# follow-up step once the universal resolution has been generated and checked.
COPY backend/pyproject.toml ./
RUN --mount=type=cache,target=/root/.cache/uv,sharing=locked \
    python -m pip install --no-cache-dir --disable-pip-version-check uv==0.10.0 && \
    uv lock --project /app && \
    uv sync --project /app --system --no-dev --no-install-project

COPY backend/archive_manager ./archive_manager
COPY branding.json /branding.json
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
COPY --from=frontend-build /frontend/dist ./frontend-dist

RUN chmod 755 /usr/local/bin/docker-entrypoint.sh

EXPOSE 8000
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["uvicorn", "archive_manager.main:app", "--host", "0.0.0.0", "--port", "8000"]
