# Use Python 3.11 as requested
FROM python:3.11-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1
ENV PYTHONPATH=/app/src

# Set work directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install dependencies
COPY pyproject.toml README.md /app/
RUN pip install --no-cache-dir .

# Copy project
COPY . /app/

# Expose port 8000
EXPOSE 8000

# Default command (can be overridden by docker-compose)
CMD ["python", "src/manage.py", "runserver", "0.0.0.0:8000"]
