# Use official Python image
FROM python:3.11-slim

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

# Collect static files
RUN mkdir -p /vol/web/static /vol/web/media

CMD ["gunicorn", "Loana.wsgi:application", "--bind", "0.0.0.0:8000"]
