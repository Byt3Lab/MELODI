FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install dependencies
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code
COPY . /app/

# Expose sidecar port
EXPOSE 8001

# Command to launch Melodi sidecar service
CMD ["python3", "core/melodi_sidecar/application.py", "--port", "8001", "--melodi-port", "8080"]
