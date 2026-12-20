FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# rarfile delegates compressed RAR member reads to an external utility.
# unar is available in Debian's main repository and avoids adding non-free unrar.
RUN apt-get update \
    && apt-get install -y --no-install-recommends unar \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY comicsmith ./comicsmith

EXPOSE 8000
CMD ["uvicorn", "comicsmith.main:app", "--host", "0.0.0.0", "--port", "8000"]
