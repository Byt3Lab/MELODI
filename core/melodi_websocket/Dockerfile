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

# Expose websocket port
EXPOSE 8002

# Command to launch Melodi websocket service
CMD ["python3", "core/melodi_websocket/application.py", "--port", "8002", "--melodi-port", "8080"]
