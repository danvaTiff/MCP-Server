# Dockerfile for Brimag MCP Server
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements file
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY old/server.py .
COPY server_simple.py .
COPY http_server.py .
COPY config.json .

# Expose port for HTTP API
EXPOSE 8080

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV API_BASE_URL=""
ENV API_KEY=""
ENV PORT=8080

# Run the simple HTTP server (accessible via web browser)
CMD ["python", "http_server.py"]
