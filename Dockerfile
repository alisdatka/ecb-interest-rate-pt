# Use Python 3.11 as the base image
FROM python:3.11-slim

# Set the working directory inside the container
WORKDIR /app

# Prevent Python from creating .pyc files
ENV PYTHONDONTWRITEBYTECODE=1

# Enable immediate Python log output
ENV PYTHONUNBUFFERED=1

# Copy Python dependencies
COPY requirements.txt .

# Install required Python packages
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code
COPY app/ ./app/

# Copy data processing and analysis modules
COPY src/ ./src/

# Create directory for the SQLite database
RUN mkdir -p /app/data

# Expose Streamlit port
EXPOSE 8501

# Initialize SQLite database before starting Streamlit
CMD ["sh", "-c", "python -m src.initialize_database && exec python -m streamlit run app/main.py --server.address=0.0.0.0 --server.port=8501"]