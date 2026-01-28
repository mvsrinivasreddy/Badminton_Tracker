# Use official Python image
FROM python:3.10-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1
ENV FLASK_ENV=production

# Set work directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y gcc libmariadb-dev libpq-dev pkg-config netcat-openbsd && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt /app/
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy project
COPY . /app/

# Create /data directory for SQLite DB (volume will be mounted here on Fly.io)
RUN mkdir -p /data

# Create /app/backup directory
RUN mkdir -p /app/backup

# Expose port 8080 for Fly.io
EXPOSE 8080

# Set environment variable for SQLite DB path (if not set, fallback to config.py default)
ENV DATABASE_URL=sqlite:////data/app.db

# Copy and set up entrypoint script
COPY entrypoint.sh /app/
RUN chmod +x /app/entrypoint.sh

# Use entrypoint script
ENTRYPOINT ["/app/entrypoint.sh"] 