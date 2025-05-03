# Use official Python image
FROM python:3.11-slim

# Install system dependencies required for psycopg2 (PostgreSQL adapter)
RUN apt-get update && \
    apt-get install -y build-essential libpq-dev && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

# Set work directory
WORKDIR /code

# Install dependencies
COPY requirements.txt /code/
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy project files
COPY . /code/

# Collect static files (optional: you may also handle this via Django commands)
RUN mkdir -p /vol/web/static /vol/web/media

# Start the application using Gunicorn
CMD ["gunicorn", "Loana.wsgi:application", "--bind", "0.0.0.0:8000"]
