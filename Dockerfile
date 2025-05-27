FROM python:3.10-slim

WORKDIR /app

# Install build dependencies for PDF processing libraries
RUN apt-get update && apt-get install -y \
    build-essential \
    wget \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create necessary directories
RUN mkdir -p local_storage output

# Expose port
EXPOSE 8000

# Set environment variables
ENV PYTHONUNBUFFERED=1
# Default environment variable (will be overridden by docker run -e or --env-file)
ENV OPENAI_API_KEY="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"

# Command to run the application
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"] 