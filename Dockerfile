FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Single worker + threads: upload jobs run in background threads and the
# UI polls them, so job state must live in one process.
CMD ["sh", "-c", "gunicorn -w 1 --threads 8 --timeout 600 -b 0.0.0.0:$PORT app:app"]
