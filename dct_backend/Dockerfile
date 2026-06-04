FROM python:3.12-slim

# System dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && python -c "import django; from django.core.management import execute_from_command_line; assert django.VERSION[:2] == (4, 2)"

# Copy project
COPY . .

# Create directories and set permissions before switching to non-root user
RUN mkdir -p /app/staticfiles /app/media /tmp/django_logs \
    && useradd -m appuser \
    && chown -R appuser:appuser /app /app/staticfiles /app/media /tmp/django_logs
USER appuser

EXPOSE 8000
