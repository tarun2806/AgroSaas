# Production-optimized Dockerfile
# Build context must be the REPOSITORY ROOT (ml/artifacts lives outside backend/):
#   docker build -f backend/Dockerfile .
FROM python:3.11-slim

# Prevent Python from writing .pyc files and buffer output
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies (runtime + ML inference)
COPY backend/requirements.txt backend/requirements-inference.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-inference.txt

# Copy the Flask application
COPY backend/ ./

# Copy trained ML artifacts (yield bundle + disease head/backbone/class index)
COPY ml/artifacts/ /app/ml_artifacts/
ENV ML_ARTIFACTS_DIR=/app/ml_artifacts

# Create directory for logs and uploads
RUN mkdir -p logs uploads

# Explicitly set Flask environment
ENV FLASK_APP=run.py

# Expose port (Internal to Docker network)
EXPOSE 8000

# Single worker + threads keeps TensorFlow RAM bounded and avoids duplicating
# in-memory rate limiters / caches across processes.
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "2", "--timeout", "120", "run:app"]
