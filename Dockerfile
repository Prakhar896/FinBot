# Dockerfile for FastAPI (Python 3.12)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Install build deps (adjust if you don't need compilation tools)
RUN apt-get update && \
    apt-get install -y --no-install-recommends build-essential gcc libffi-dev && \
    rm -rf /var/lib/apt/lists/*

# Create app user
# RUN groupadd -r app && useradd -r -g app app

ARG UID=1000
ARG GID=1000
RUN groupadd -g ${GID} app && useradd -u ${UID} -g app -m app

WORKDIR /app

# Install Python deps (cache layer)
COPY requirements.txt /app/
RUN python -m pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy source code (source folder is ./app)
COPY ./app /app

# # Copy credentials
# COPY .env /app/.env
# COPY ./serviceAccountKey.json /app/serviceAccountKey.json # UNCOMMENT FOR PROD

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Use non-root user
RUN chown -R app:app /app
RUN chown app:app /entrypoint.sh
# RUN mkdir -p /app/data && chown -R app:app /app/data
USER app

EXPOSE 8000

ENTRYPOINT [ "/entrypoint.sh" ]
