# Build the React application.
FROM node:22-alpine AS frontend-build
WORKDIR /frontend
COPY frontend/package.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

# Run the API and serve the compiled frontend from one container.
FROM python:3.12-slim-trixie AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    COMICSMITH_CONFIG_DIR=/config

WORKDIR /app

# rarfile uses 7-Zip for compressed RAR members. Debian packages the RAR
# support plugin separately in the non-free repository component.
RUN set -eux; \
    if [ -f /etc/apt/sources.list.d/debian.sources ]; then \
        sed -i 's/^Components: main$/Components: main contrib non-free non-free-firmware/' /etc/apt/sources.list.d/debian.sources; \
    else \
        sed -i 's/ main$/ main contrib non-free non-free-firmware/' /etc/apt/sources.list; \
    fi; \
    apt-get update; \
    apt-get install -y --no-install-recommends 7zip 7zip-rar; \
    7z i | grep -q 'Rar'; \
    rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/comicsmith ./comicsmith
COPY --from=frontend-build /frontend/dist ./frontend-dist

EXPOSE 8000
CMD ["uvicorn", "comicsmith.main:app", "--host", "0.0.0.0", "--port", "8000"]
