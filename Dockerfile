# Build the React application.
FROM node:22-alpine AS frontend-build
WORKDIR /frontend
COPY frontend/package.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

# Run the API and serve the compiled frontend from one container.
FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    COMICSMITH_CONFIG_DIR=/config

WORKDIR /app

# rarfile delegates compressed RAR member reads to an external utility.
RUN apt-get update \
    && apt-get install -y --no-install-recommends unar \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/comicsmith ./comicsmith
COPY --from=frontend-build /frontend/dist ./frontend-dist

EXPOSE 8000
CMD ["uvicorn", "comicsmith.main:app", "--host", "0.0.0.0", "--port", "8000"]
