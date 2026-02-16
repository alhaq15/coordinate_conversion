# Base image Python resmi
FROM python:3.11-slim

# Set working directory di container
WORKDIR /app

# Copy file dependency
COPY requirements.txt .

# Install dependency
RUN pip install --no-cache-dir -r requirements.txt

# Copy seluruh source code
COPY . .

# Perintah default saat container dijalankan
EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
