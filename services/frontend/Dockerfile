# Build from the services/ folder, because common.py is shared:
#   docker build -f services/frontend/Dockerfile services
FROM python:3.12-slim
WORKDIR /app

# Installed before the code is copied, so Docker can reuse this step
# when only the code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY common.py .
COPY frontend/ frontend/

# Run as a normal user instead of root.
USER 10001
EXPOSE 8000
CMD ["uvicorn", "frontend.main:app", "--host", "0.0.0.0", "--port", "8000"]
