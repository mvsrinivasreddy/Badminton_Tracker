#!/bin/bash

# Exit on any error
set -e

echo "Starting Badminton App..."

# Create necessary directories if they don't exist
mkdir -p /app/logs
mkdir -p /app/backup

# Wait for database to be ready (if using external database)
# Uncomment if using external database like Cloud SQL
# echo "Waiting for database to be ready..."
# while ! nc -z $DB_HOST $DB_PORT; do
#   sleep 1
# done

# Set Flask app environment variable
export FLASK_APP=run.py

# Run database migrations
echo "Running database migrations..."
flask db upgrade

# Start the application
echo "Starting Flask application..."
exec gunicorn --bind 0.0.0.0:8080 --workers 1 --timeout 120 --access-logfile - --error-logfile - run:app 